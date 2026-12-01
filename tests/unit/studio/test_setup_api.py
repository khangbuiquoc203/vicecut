"""Health, setup wizard, model recommendation and model downloads, on the demo adapters."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FakeClock
from vicecut.adapters.llm.pull import OllamaPuller
from vicecut.adapters.storage.sqlite import Database
from vicecut.adapters.storage.sqlite.app_state_store import SqliteAppStateStore
from vicecut.application.use_cases.setup import SetupService
from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import Studio, build_studio
from vicecut.domain.errors import DomainError, ExternalServiceError
from vicecut.domain.setup import STEPS, SetupStep


def make_studio(tmp_path: Path, first_run: bool) -> Studio:
    adapters = DemoStudioAdapters(tmp_path, step_s=0.0, first_run=first_run)
    return build_studio(adapters, demo=True, spa_dir=tmp_path)


@pytest.fixture
def api(tmp_path: Path) -> Iterator[TestClient]:
    studio = make_studio(tmp_path, first_run=True)
    yield TestClient(studio.app)
    studio.shutdown()


def wait_for(api: TestClient, job_id: str) -> dict[str, object]:
    for _ in range(200):
        job: dict[str, object] = api.get(f"/api/v1/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def run_health(api: TestClient) -> dict[str, object]:
    accepted = api.post("/api/v1/health:run")
    assert accepted.status_code == 202
    assert wait_for(api, accepted.json()["job_id"])["status"] == "succeeded"
    report: dict[str, object] = api.get("/api/v1/health").json()
    return report


def states(report: dict[str, object]) -> dict[str, str]:
    results = report["results"]
    assert isinstance(results, list)
    return {r["id"]: r["state"] for r in results}


class TestHealthApi:
    def test_nothing_is_known_before_the_first_run(self, api: TestClient) -> None:
        report = api.get("/api/v1/health").json()
        assert report == {"checked_at": None, "overall": None, "can_start": True, "results": []}

    def test_the_demo_machine_starts_with_a_blocker_that_check_again_clears(
        self, api: TestClient
    ) -> None:
        first = run_health(api)
        assert first["overall"] == "blocker" and first["can_start"] is False
        assert states(first)["ffmpeg"] == "blocker" and states(first)["llm_model"] == "warning"
        ffmpeg = next(r for r in first["results"] if r["id"] == "ffmpeg")  # type: ignore[attr-defined,union-attr]
        assert ffmpeg["fix_hint"] and ffmpeg["detail"]
        second = run_health(api)
        assert states(second)["ffmpeg"] == "ok" and second["can_start"] is True


class TestSetupApi:
    def test_a_fresh_install_starts_at_the_welcome_step(self, api: TestClient) -> None:
        body = api.get("/api/v1/setup").json()
        assert body == {"completed": False, "step": "welcome", "steps": [s.value for s in STEPS]}

    def test_progress_is_kept_on_the_server(self, api: TestClient) -> None:
        assert api.put("/api/v1/setup", json={"step": "models"}).json()["step"] == "models"
        assert api.get("/api/v1/setup").json()["step"] == "models"

    def test_unknown_steps_are_refused(self, api: TestClient) -> None:
        assert api.put("/api/v1/setup", json={"step": "party"}).status_code == 422

    def test_complete_then_reopen(self, api: TestClient) -> None:
        done = api.post("/api/v1/setup:complete").json()
        assert done["completed"] is True
        assert api.put("/api/v1/setup", json={"step": "system"}).status_code == 422  # already done
        again = api.post("/api/v1/setup:reopen").json()
        assert again["completed"] is False and again["step"] == "welcome"

    def test_the_demo_is_set_up_unless_asked_to_be_a_new_install(self, tmp_path: Path) -> None:
        studio = make_studio(tmp_path / "ready", first_run=False)
        try:
            assert TestClient(studio.app).get("/api/v1/setup").json()["completed"] is True
        finally:
            studio.shutdown()

    def test_the_recommendation_matches_the_demo_machine(self, api: TestClient) -> None:
        body = api.get("/api/v1/setup/recommendation").json()
        assert body["tier"] == "gpu_high" and body["gpu_name"].startswith("NVIDIA")
        assert body["whisper"] == {"model": "large-v3", "device": "cuda", "compute_type": "float16"}
        assert body["judge_provider"] == "llm" and body["llm_model"] == "qwen2.5:14b-instruct"
        assert body["installed_models"] == []  # the demo has no model until it is "pulled"


class TestModelDownloads:
    def test_pulling_a_model_shows_up_in_the_checks_and_the_recommendation(
        self, api: TestClient
    ) -> None:
        accepted = api.post("/api/v1/models/ollama:pull", json={"model": "qwen2.5:7b-instruct"})
        assert accepted.status_code == 202
        job = wait_for(api, accepted.json()["job_id"])
        assert job["status"] == "succeeded" and job["result_ref"] == "qwen2.5:7b-instruct"
        assert states(run_health(api))["llm_model"] == "ok"
        recommended = api.get("/api/v1/setup/recommendation").json()
        assert recommended["judge_provider"] == "llm" and recommended["installed_models"]

    def test_a_blank_model_means_the_one_in_settings(self, api: TestClient) -> None:
        job = wait_for(api, api.post("/api/v1/models/ollama:pull", json={}).json()["job_id"])
        assert job["status"] == "succeeded" and job["result_ref"] == "qwen2.5:7b-instruct"

    def test_bad_model_names_fail_the_job_with_a_reason(self, api: TestClient) -> None:
        accepted = api.post("/api/v1/models/ollama:pull", json={"model": "two words"})
        job = wait_for(api, accepted.json()["job_id"])
        assert job["status"] == "failed" and "model name" in str(job["error"])

    def test_the_speech_model_download(self, api: TestClient) -> None:
        assert states(run_health(api))["whisper_model"] == "warning"
        accepted = api.post("/api/v1/models/whisper:download", json={})
        assert wait_for(api, accepted.json()["job_id"])["status"] == "succeeded"
        assert states(run_health(api))["whisper_model"] == "ok"


class TestSetupService:
    def service(self, tmp_path: Path, default_completed: bool = False) -> SetupService:
        db = Database(tmp_path / "db.sqlite", FakeClock())
        db.migrate()
        return SetupService(SqliteAppStateStore(db, FakeClock()), default_completed)

    def test_progress_survives_a_new_service_on_the_same_database(self, tmp_path: Path) -> None:
        first = self.service(tmp_path)
        first.move_to(SetupStep.STREAMERS)
        assert self.service(tmp_path).progress().step is SetupStep.STREAMERS
        first.complete()
        assert self.service(tmp_path).progress().completed

    def test_the_default_applies_until_something_is_saved(self, tmp_path: Path) -> None:
        assert self.service(tmp_path, default_completed=True).progress().completed
        fresh = self.service(tmp_path / "other")
        assert not fresh.progress().completed

    def test_an_unknown_stored_step_starts_over(self, tmp_path: Path) -> None:
        db = Database(tmp_path / "db.sqlite", FakeClock())
        db.migrate()
        store = SqliteAppStateStore(db, FakeClock())
        store.set("setup", "step-from-the-future")
        assert SetupService(store).progress().step is SetupStep.WELCOME

    def test_cannot_move_when_completed(self, tmp_path: Path) -> None:
        service = self.service(tmp_path)
        service.complete()
        with pytest.raises(DomainError, match="already completed"):
            service.move_to(SetupStep.MODELS)


class StreamClient:
    def __init__(self, lines: list[str]) -> None:
        self.lines = lines

    def stream_lines(self, request: object) -> Iterator[str]:
        yield from self.lines


class TestOllamaPuller:
    def pull(self, lines: list[str]) -> list[tuple[float, str]]:
        seen: list[tuple[float, str]] = []
        puller = OllamaPuller(lambda host: StreamClient(lines))
        puller.pull("http://localhost:11434/v1", "m", lambda f, s: seen.append((f, s)))
        return seen

    def test_progress_grows_with_the_downloaded_bytes_and_ends_at_one(self) -> None:
        seen = self.pull(
            [
                '{"status":"pulling manifest"}',
                '{"status":"pulling aaa","digest":"aaa","total":100,"completed":25}',
                '{"status":"pulling aaa","digest":"aaa","total":100,"completed":100}',
                "not json at all",
                '{"status":"success"}',
            ]
        )
        fractions = [f for f, _ in seen]
        assert fractions[0] == 0.0 and fractions[1] == 0.25 and fractions[2] == 0.99
        assert fractions[-1] == 1.0 and fractions == sorted(fractions)
        assert seen[0][1] == "pulling manifest"

    def test_an_error_line_fails_with_the_servers_message(self) -> None:
        with pytest.raises(ExternalServiceError, match="file does not exist"):
            self.pull(['{"error":"pull model manifest: file does not exist"}'])
