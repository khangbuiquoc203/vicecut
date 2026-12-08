"""The replayable demo answers the same way on every start, so its API can be recorded."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from vicecut.adapters.system import CountingIds, FixedClock
from vicecut.bootstrap.factories.demo_replayable import ReplayableDemoAdapters
from vicecut.bootstrap.serve import add_commands, demo_adapters
from vicecut.bootstrap.studio import build_studio


def test_a_fixed_clock_always_tells_the_same_time() -> None:
    clock = FixedClock(datetime(2026, 12, 1, tzinfo=UTC))
    assert clock.now() == clock.now() == datetime(2026, 12, 1, tzinfo=UTC)


def test_counting_ids_are_predictable_and_look_like_real_ones() -> None:
    ids = CountingIds()
    assert [ids.new_id(), ids.new_id()] == ["000000000001", "000000000002"]


def answers(tmp_path: Path) -> list[object]:
    studio = build_studio(ReplayableDemoAdapters(tmp_path), demo=True, spa_dir=tmp_path)
    api = TestClient(studio.app)
    try:
        return [api.get(f"/api/v1/{path}").json() for path in ("channels", "videos/found", "clips")]
    finally:
        studio.shutdown()


def test_two_starts_give_the_same_answers(tmp_path: Path) -> None:
    assert answers(tmp_path / "a") == answers(tmp_path / "b")


def test_a_job_has_finished_when_its_request_returns(tmp_path: Path) -> None:
    """A recording must not depend on how fast the machine runs the job's thread."""
    studio = build_studio(ReplayableDemoAdapters(tmp_path), demo=True, spa_dir=tmp_path)
    api = TestClient(studio.app)
    try:
        scan = {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "max_clips": 2}
        assert api.post("/api/v1/scans", json=scan).status_code == 202
        assert [job["status"] for job in api.get("/api/v1/jobs").json()] == ["succeeded"]
    finally:
        studio.shutdown()


def test_serve_replayable_picks_the_replayable_demo() -> None:
    parser = argparse.ArgumentParser()
    add_commands(parser.add_subparsers())
    args = parser.parse_args(["serve", "--demo", "--replayable"])
    assert isinstance(demo_adapters(args), ReplayableDemoAdapters)
    plain = demo_adapters(parser.parse_args(["serve", "--demo"]))
    assert not isinstance(plain, ReplayableDemoAdapters)


def test_the_render_preview_is_the_same_picture_on_every_machine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No ffmpeg involved: its PNG bytes differ between ffmpeg builds, and CI may have none."""
    monkeypatch.setenv("PATH", str(tmp_path))
    pictures = []
    for name in ("a", "b"):
        studio = build_studio(ReplayableDemoAdapters(tmp_path / name), demo=True, spa_dir=tmp_path)
        answer = TestClient(studio.app).post("/api/v1/settings/render:preview", json={"draft": {}})
        studio.shutdown()
        assert answer.status_code == 200 and answer.headers["content-type"] == "image/png"
        pictures.append(answer.content)
    assert pictures[0] == pictures[1] and pictures[0].startswith(b"\x89PNG\r\n\x1a\n")
