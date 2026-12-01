"""Settings API on the demo adapters: ETag/If-Match, 428/412/422, tools, write-only secrets."""

from __future__ import annotations

import logging
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import Studio, build_studio

SECRET = "123456:super-secret-telegram-token"  # noqa: S105 - test value


@pytest.fixture
def studio(tmp_path: Path) -> Iterator[Studio]:
    built = build_studio(DemoStudioAdapters(tmp_path, step_s=0.0), demo=True, spa_dir=tmp_path)
    yield built
    built.shutdown()


@pytest.fixture
def api(studio: Studio) -> TestClient:
    return TestClient(studio.app)


def patch(api: TestClient, body: object, version: int | str | None = 1) -> object:
    headers = {} if version is None else {"If-Match": f'"{version}"'}
    return api.patch("/api/v1/settings", json=body, headers=headers)


def test_get_returns_etag_and_values(api: TestClient) -> None:
    response = api.get("/api/v1/settings")
    assert response.status_code == 200 and response.headers["etag"] == '"1"'
    body = response.json()
    assert body["preset"] == "balanced" and body["values"]["publishing"]["mode"] == "dry_run"
    assert "Nguồn" in body["values"]["publishing"]["caption_template"]  # audience text stays vi


def test_patch_needs_if_match_and_the_current_version(api: TestClient) -> None:
    body = {"ai": {"min_viral_score": 8}, "live": {"segment_s": 6}}
    missing = patch(api, body, None)
    assert missing.status_code == 428 and missing.json()["code"] == "precondition_required"
    assert patch(api, body, "nope").status_code == 428
    saved = patch(api, body)
    assert saved.status_code == 200 and saved.headers["etag"] == '"2"'
    update = saved.json()
    assert update["apply_level"] == "engine_restart"
    assert [c["path"] for c in update["changes"]] == ["ai.min_viral_score", "live.segment_s"]
    stale = patch(api, {"ai": {"min_viral_score": 5}}, 1)
    assert stale.status_code == 412 and stale.json()["code"] == "version_conflict"


def test_validation_errors_point_at_fields(api: TestClient) -> None:
    response = patch(api, {"ai": {"min_viral_score": 11}, "publishing": {"caption_template": "x"}})
    assert response.status_code == 422
    errors = {e["path"]: e["code"] for e in response.json()["errors"]}
    assert errors == {
        "ai.min_viral_score": "too_large",
        "publishing.caption_template": "missing_placeholder",
    }
    unknown = patch(api, {"ai": {"nope": 1}})
    assert unknown.json()["errors"][0]["path"] == "ai.nope"


def test_schema_presets_reset_history_and_revert(api: TestClient) -> None:
    schema = api.get("/api/v1/settings/schema").json()
    fields = {f["path"]: f for f in schema["fields"]}
    assert schema["sections"][0] == "detection" and fields["ai.min_viral_score"]["maximum"] == 10
    assert fields["discovery.queries"]["content_language"] == "vi"
    assert fields["live.segment_s"]["apply_level"] == "engine_restart"
    assert {p["name"] for p in api.get("/api/v1/settings/presets").json()} == {
        "cautious", "balanced", "aggressive"
    }  # fmt: skip
    headers = {"If-Match": '"1"'}
    applied = api.post(
        "/api/v1/settings:apply-preset", json={"preset": "aggressive"}, headers=headers
    )
    assert applied.json()["settings"]["preset"] == "aggressive"
    bad = api.post(
        "/api/v1/settings:apply-preset", json={"preset": "x"}, headers={"If-Match": '"2"'}
    )
    assert bad.status_code == 422
    reset = api.post("/api/v1/settings/detection:reset", headers={"If-Match": '"2"'})
    assert reset.json()["settings"]["preset"] == "balanced"
    history = api.get("/api/v1/settings/history").json()
    assert [h["version"] for h in history] == [3, 2, 1]
    reverted = api.post(
        f"/api/v1/settings/history/{history[1]['id']}:revert", headers={"If-Match": '"3"'}
    )
    assert reverted.json()["settings"]["preset"] == "aggressive"
    facts = {f["key"]: f["value"] for f in api.get("/api/v1/settings/system").json()}
    assert facts["log_level"] == "INFO"


def test_secrets_are_write_only_and_never_leak(
    api: TestClient, studio: Studio, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    put = api.put("/api/v1/secrets/telegram_bot_token", json={"value": SECRET})
    assert put.status_code == 200 and put.json()["is_set"] and put.json()["source"] == "vault"
    listed = api.get("/api/v1/secrets")
    assert {s["name"] for s in listed.json()} >= {"telegram_bot_token", "llm_api_key"}
    enabled = patch(api, {"notifications": {"telegram_enabled": True, "telegram_chat_id": "-100"}})
    assert enabled.status_code == 200
    test = api.post("/api/v1/settings/notifications:test", json={"draft": {}})
    assert test.status_code == 204
    responses = [
        put,
        listed,
        enabled,
        test,
        api.get("/api/v1/settings"),
        api.get("/api/v1/secrets"),
    ]
    assert all(SECRET not in r.text for r in responses)
    assert SECRET not in caplog.text
    assert all(SECRET not in str(dict(e.event.payload)) for e in studio_events(api))
    assert api.put("/api/v1/secrets/nope", json={"value": "x"}).status_code == 404
    assert api.delete("/api/v1/secrets/telegram_bot_token").status_code == 204
    assert api.delete("/api/v1/secrets/telegram_bot_token").status_code == 404


def studio_events(api: TestClient) -> list:  # type: ignore[type-arg]  # SequencedEvent list
    deps = api.app.state.deps  # type: ignore[attr-defined]  # FastAPI app state
    return list(deps.events.since(0))


def test_tools_run_on_the_unsaved_draft(api: TestClient) -> None:
    ai = api.post("/api/v1/settings/ai:test", json={"draft": {"ai": {"llm_model": "gemma3:12b"}}})
    assert ai.json() == {
        "latency_ms": 420, "reply": "OK", "model": "gemma3:12b",
        "installed_models": ["qwen2.5:7b-instruct", "gemma3:12b"], "model_installed": True,
    }  # fmt: skip
    draft = {"publishing": {"caption_template": "{caption} — {streamer}", "base_hashtags": ["#vn"]}}
    caption = api.post("/api/v1/settings/publishing:preview-caption", json={"draft": draft})
    assert caption.json()["caption"].endswith("— Mèo Lười Gaming")
    invalid = api.post(
        "/api/v1/settings/publishing:preview-caption",
        json={"draft": {"publishing": {"caption_template": "x"}}},
    )
    assert invalid.status_code == 422
    no_chat = api.post("/api/v1/settings/notifications:test", json={"draft": {}})
    assert no_chat.status_code == 422


@pytest.mark.ffmpeg
@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")
def test_render_preview_is_a_png(api: TestClient) -> None:
    response = api.post(
        "/api/v1/settings/render:preview", json={"draft": {"render": {"uppercase": True}}}
    )
    assert response.status_code == 200 and response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")
