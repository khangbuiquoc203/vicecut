"""Studio web API end-to-end on the demo adapters (no network, no real sleeping)."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import Studio, build_studio, check_bind
from vicecut.domain.errors import ConfigError


@pytest.fixture
def studio(tmp_path: Path) -> Iterator[Studio]:
    built = build_studio(DemoStudioAdapters(tmp_path, step_s=0.0), demo=True, spa_dir=tmp_path)
    yield built
    built.shutdown()


@pytest.fixture
def api(studio: Studio) -> TestClient:
    return TestClient(studio.app)


def wait_for_job(api: TestClient, job_id: str) -> dict[str, object]:
    for _ in range(200):  # the pool thread finishes almost at once (step_s=0)
        job: dict[str, object] = api.get(f"/api/v1/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_system_info_and_health(api: TestClient) -> None:
    assert api.get("/api/v1/healthz").json() == {"status": "ok"}
    info = api.get("/api/v1/system/info").json()
    assert info["demo"] is True and {"scan_vod", "rehook_clip"} <= set(info["job_kinds"])
    assert "default-src 'self'" in api.get("/api/v1/healthz").headers["content-security-policy"]


def test_dashboard_counts_seeded_clips(api: TestClient) -> None:
    summary = api.get("/api/v1/dashboard/summary").json()
    assert summary["clips_total"] == 6 and summary["pending_review"] == 6
    assert summary["engine"]["state"] == "stopped"


def test_clip_list_detail_and_pagination(api: TestClient) -> None:
    page = api.get("/api/v1/clips", params={"limit": 4}).json()
    assert len(page["items"]) == 4 and page["next_cursor"] == page["items"][-1]["id"]
    rest = api.get("/api/v1/clips", params={"limit": 4, "cursor": page["next_cursor"]}).json()
    assert len(rest["items"]) == 2 and rest["next_cursor"] is None
    detail = api.get(f"/api/v1/clips/{page['items'][0]['id']}").json()
    assert detail["hashtags"] == ["#vicecity", "#streamerviet"] and detail["media_url"] is None
    assert all(item["media_url"] is None for item in page["items"])


def test_list_items_link_media_that_exists(
    api: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # demo clips live at relative paths demo-clip-N.mp4
    (tmp_path / "demo-clip-1.mp4").write_bytes(b"\x00" * 16)
    items = {c["id"]: c for c in api.get("/api/v1/clips").json()["items"]}
    assert items["demo-clip-1"]["media_url"] == "/api/v1/clips/demo-clip-1/versions/1/media"
    assert items["demo-clip-2"]["media_url"] is None
    assert api.get(items["demo-clip-1"]["media_url"]).status_code == 200
    assert items["demo-clip-1"]["thumbnail_url"] == "/api/v1/clips/demo-clip-1/versions/1/thumbnail"
    assert items["demo-clip-2"]["thumbnail_url"] is None


def test_approve_queues_a_publication_and_reject_is_terminal(api: TestClient) -> None:
    approved = api.post("/api/v1/clips/demo-clip-1:approve").json()
    assert approved == {"id": "demo-clip-1", "status": "scheduled"}
    publications = api.get("/api/v1/publications").json()
    assert [p["clip_id"] for p in publications] == ["demo-clip-1"]
    assert publications[0]["status"] == "queued"
    assert api.post("/api/v1/clips/demo-clip-2:reject").json()["status"] == "rejected"
    conflict = api.post("/api/v1/clips/demo-clip-2:approve")
    assert conflict.status_code == 409
    assert conflict.headers["content-type"] == "application/problem+json"
    assert conflict.json()["code"] == "invalid_transition"
    filtered = api.get("/api/v1/clips", params={"status": "rejected"}).json()["items"]
    assert [c["id"] for c in filtered] == ["demo-clip-2"]


def test_missing_things_are_404_problems(api: TestClient) -> None:
    for path in (
        "/api/v1/clips/nope",
        "/api/v1/jobs/nope",
        "/api/v1/clips/demo-clip-1/versions/1/media",
        "/api/v1/clips/demo-clip-1/versions/1/thumbnail",
    ):
        response = api.get(path)
        assert response.status_code == 404 and response.json()["code"] == "not_found"
    assert api.get("/api/v1/clips/demo-clip-1/versions/2/media").status_code == 404
    assert api.get("/api/v1/clips/demo-clip-1/versions/2/thumbnail").status_code == 404
    assert api.post("/api/v1/clips/nope:rehook").status_code == 404


def test_scan_job_runs_and_reports(api: TestClient) -> None:
    accepted = api.post(
        "/api/v1/scans", json={"url": "https://www.youtube.com/watch?v=x", "max_clips": 2}
    )
    assert accepted.status_code == 202
    job = wait_for_job(api, accepted.json()["job_id"])
    assert job["status"] == "succeeded" and job["progress"] == 1.0
    assert job["params"] == {"url": "https://www.youtube.com/watch?v=x", "max_clips": "2"}
    assert [j["id"] for j in api.get("/api/v1/jobs").json()] == [job["id"]]
    assert api.post(f"/api/v1/jobs/{job['id']}:cancel").status_code == 422  # already finished
    invalid = api.post("/api/v1/scans", json={"url": "short", "max_clips": 99})
    assert invalid.status_code == 422


def test_scan_job_exposes_stages_items_and_its_log(api: TestClient) -> None:
    accepted = api.post("/api/v1/scans", json={"url": "https://www.youtube.com/watch?v=x"})
    job = wait_for_job(api, accepted.json()["job_id"])
    detail = job["detail"]
    assert isinstance(detail, dict) and detail["overall"] == 1.0 and detail["eta_s"] == 0.0
    keys = [stage["key"] for stage in detail["stages"]]
    assert keys == [
        "metadata", "comments", "audio", "speech", "chat_replay", "detecting", "selecting",
        "downloading", "transcribing", "trimming", "rating", "rendering",
    ]  # fmt: skip
    assert {stage["status"] for stage in detail["stages"]} == {"done"}
    rendering = detail["stages"][-1]
    assert rendering["items_done"] == 3 and rendering["metrics"]["seconds_total"] == 45.0
    statuses = [item["status"] for item in detail["items"]]
    assert statuses.count("done") == 3 and statuses.count("rejected") == 1
    rejected = next(item for item in detail["items"] if item["status"] == "rejected")
    assert "score 4" in rejected["reason"]
    log = api.get(f"/api/v1/jobs/{job['id']}/events").json()
    assert any(line["message"].startswith("Downloading region") for line in log)
    assert all({"at", "message"} == set(line) for line in log)
    assert api.get("/api/v1/jobs/nope/events").status_code == 404


def test_engine_start_stop_and_conflicts(api: TestClient) -> None:
    assert api.post("/api/v1/engine:start").json()["state"] == "running"
    assert api.post("/api/v1/engine:start").status_code == 409
    assert api.post("/api/v1/engine:restart").json()["state"] == "running"
    assert api.post("/api/v1/engine:stop").json()["state"] == "stopped"
    assert api.get("/api/v1/engine").json() == {"state": "stopped", "detail": ""}


def test_spa_fallback_serves_index_but_not_for_api(tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Studio</title>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    built = build_studio(DemoStudioAdapters(tmp_path / "data", step_s=0.0), True, spa_dir=tmp_path)
    client = TestClient(built.app)
    assert "Studio" in client.get("/clips/abc").text
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/api/v1/unknown").status_code == 404
    built.shutdown()


def test_bind_beyond_localhost_is_refused() -> None:
    check_bind("127.0.0.1", password_protected=False)
    with pytest.raises(ConfigError):
        check_bind("0.0.0.0", password_protected=False)  # noqa: S104 - the point of the test


def test_patch_clip_copy(api: TestClient) -> None:
    body = {"caption": "Caption mới", "hashtags": ["vn", "#gaming"]}
    detail = api.patch("/api/v1/clips/demo-clip-1", json=body).json()
    assert detail["caption"] == "Caption mới" and detail["hashtags"] == ["#vn", "#gaming"]
    too_long = api.patch("/api/v1/clips/demo-clip-1", json={"caption": "x" * 2201, "hashtags": []})
    assert too_long.status_code == 422
    assert api.patch("/api/v1/clips/nope", json=body).status_code == 404


def test_channels_list_add_change_and_remove(api: TestClient) -> None:
    listed = api.get("/api/v1/channels").json()
    assert {c["name"] for c in listed} >= {"Mèo Lười Gaming", "Tí Tởn TV"}
    meo = next(c for c in listed if c["name"] == "Mèo Lười Gaming")
    assert meo["status"] == "following" and meo["clips_7d"] == 2 and meo["avg_score"] == 7.5
    added = api.post("/api/v1/channels", json={"ref": "@kenhmoi", "name": ""})
    assert added.status_code == 201 and added.json()["status"] == "following"
    channel_id = added.json()["id"]
    assert api.post("/api/v1/channels", json={"ref": "@kenhmoi", "name": ""}).status_code == 422
    assert api.post(f"/api/v1/channels/{channel_id}:pause").json()["status"] == "paused"
    assert api.post(f"/api/v1/channels/{channel_id}:follow").json()["status"] == "following"
    assert api.patch(f"/api/v1/channels/{channel_id}", json={"priority": 5}).json()["priority"] == 5
    assert api.patch(f"/api/v1/channels/{channel_id}", json={"priority": 9}).status_code == 422
    assert api.post(f"/api/v1/channels/{channel_id}:block").json()["status"] == "blocked"
    assert api.post(f"/api/v1/channels/{channel_id}:pause").status_code == 409
    blocked = api.get("/api/v1/channels", params={"status": "blocked"}).json()
    assert [c["id"] for c in blocked] == [channel_id]
    assert api.delete(f"/api/v1/channels/{channel_id}").status_code == 204
    assert api.delete(f"/api/v1/channels/{channel_id}").status_code == 404


def test_an_approved_clip_is_posted_without_the_engine(studio: Studio, api: TestClient) -> None:
    """The demo clips here have no video file: the post fails with a clear reason (it used to
    crash the round and leave the post queued for good) and the clip follows its post."""
    assert api.post("/api/v1/clips/demo-clip-1:approve").json()["status"] == "scheduled"
    assert api.get("/api/v1/engine").json()["state"] == "stopped"
    studio.publishing.tick()  # what the timer does every publish_interval_s
    post = api.get("/api/v1/publications").json()[0]
    assert post["status"] == "failed" and "clip file is missing" in post["error"]
    assert api.get("/api/v1/clips/demo-clip-1").json()["status"] == "failed"
    assert api.get("/api/v1/dashboard/summary").json()["failed_publications"] == 1
    retried = api.post(f"/api/v1/publications/{post['id']}:retry").json()
    assert retried == {"id": post["id"], "status": "queued"}
    assert api.get("/api/v1/clips/demo-clip-1").json()["status"] == "scheduled"


def test_retry_and_release_answer_with_problems(api: TestClient) -> None:
    assert api.post("/api/v1/publications/nope:retry").status_code == 404
    api.post("/api/v1/clips/demo-clip-1:approve")
    post_id = api.get("/api/v1/publications").json()[0]["id"]
    assert api.post(f"/api/v1/publications/{post_id}:retry").status_code == 409
    assert api.post(f"/api/v1/publications/{post_id}:release").status_code == 409


def test_reject_then_reopen_brings_the_clip_back(api: TestClient) -> None:
    assert api.post("/api/v1/clips/demo-clip-2:reject").json()["status"] == "rejected"
    assert api.post("/api/v1/clips/demo-clip-2:reopen").json()["status"] == "pending_review"
    assert api.post("/api/v1/clips/demo-clip-2:reopen").status_code == 409


def test_scanning_the_same_link_twice_makes_one_job(api: TestClient) -> None:
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    first = api.post("/api/v1/scans", json={"url": url, "max_clips": None}).json()
    again = api.post("/api/v1/scans", json={"url": url, "max_clips": None}).json()
    if first["existing"] is False and again["existing"] is True:
        assert again["job_id"] == first["job_id"]
    else:  # the demo scan finished between the two requests (step_s=0): a new scan is right
        assert again["existing"] is False
    wait_for_job(api, again["job_id"])


def test_the_post_preview_matches_the_queued_post(api: TestClient) -> None:
    api.patch("/api/v1/clips/demo-clip-3", json={"caption": "CAPTION", "hashtags": ["mytag"]})
    preview = api.get("/api/v1/clips/demo-clip-3/post-preview").json()["caption"]
    api.post("/api/v1/clips/demo-clip-3:approve")
    post = next(p for p in api.get("/api/v1/publications").json() if p["clip_id"] == "demo-clip-3")
    assert preview == post["caption"] and preview.startswith("CAPTION\n#mytag")
    assert api.get("/api/v1/clips/nope/post-preview").status_code == 404


def test_a_dismissed_video_is_listed_as_hidden_and_can_be_restored(api: TestClient) -> None:
    video_id = api.get("/api/v1/videos/found").json()[0]["video_id"]
    api.post(f"/api/v1/videos/found/{video_id}:dismiss")
    hidden = api.get("/api/v1/videos/found", params={"status": "dismissed"}).json()
    assert [v["video_id"] for v in hidden] == [video_id]
    assert api.post(f"/api/v1/videos/found/{video_id}:restore").status_code == 204
    assert video_id in [v["video_id"] for v in api.get("/api/v1/videos/found").json()]
    assert api.post(f"/api/v1/videos/found/{video_id}:restore").status_code == 409


def test_pausing_keeps_approved_clips_in_the_queue(studio: Studio, api: TestClient) -> None:
    version = api.get("/api/v1/settings").json()["version"]
    saved = api.patch(
        "/api/v1/settings",
        json={"publishing": {"paused": True}},
        headers={"If-Match": f'"{version}"'},
    )
    assert saved.status_code == 200
    api.post("/api/v1/clips/demo-clip-1:approve")
    studio.publishing.tick()
    assert api.get("/api/v1/publications").json()[0]["status"] == "queued"
    assert api.get("/api/v1/clips/demo-clip-1").json()["status"] == "scheduled"


def test_storage_reports_the_data_folder_against_the_limit(api: TestClient) -> None:
    status = api.get("/api/v1/storage").json()
    assert status["limit_bytes"] == 50 * 1024**3 and status["keep_days"] == 30
    assert status["over_limit"] is False
    assert {p["name"] for p in status["parts"]} == {"clips", "footage", "recordings", "other"}
    assert status["used_bytes"] == sum(p["bytes"] for p in status["parts"]) > 0  # the database
    assert api.post("/api/v1/storage:clean").json() == {"deleted": 0, "freed_bytes": 0, "failed": 0}
