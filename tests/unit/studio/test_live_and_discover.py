"""Live board (what is recording), discovery suggestions, and the API behind both pages."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FakeClock, SequentialIds, make_stream
from tests.unit.studio.test_channels import InMemoryChannels
from vicecut.application.live import (
    LiveStreamCollector,
    LiveSupervisor,
    StaticWatchlist,
    WatchSettings,
)
from vicecut.application.live_board import LiveBoard
from vicecut.application.use_cases.suggestions import (
    MAX_NOTE_TITLE,
    SuggestingDiscovery,
    suggestion_note,
)
from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import Studio, build_studio
from vicecut.domain.channels import ChannelStatus
from vicecut.domain.models import Channel, LiveStream


class FakeDiscovery:
    def __init__(self, streams: Sequence[LiveStream]) -> None:
        self.streams = streams

    def discover(self) -> Sequence[LiveStream]:
        return self.streams


class FakeFinder:
    def find_live(self, channel: Channel) -> LiveStream | None:
        return None


class Handle:
    def __init__(self) -> None:
        self.alive = True

    def is_alive(self) -> bool:
        return self.alive

    def stop(self) -> None:
        self.alive = False

    def join(self, timeout: float) -> None:
        return None


class TestLiveBoard:
    def test_tracks_sessions_and_counts_moments(self) -> None:
        clock = FakeClock()
        board = LiveBoard(clock)
        board.started(make_stream("a", viewers=900))
        clock.current = clock.current.replace(minute=5)
        board.started(make_stream("b", auto=True))
        board.moment_detected("a")
        board.moment_detected("a")
        board.moment_detected("gone")  # unknown sessions are ignored
        first, second = board.snapshot()
        assert (first.video_id, first.viewers, first.moments) == ("a", 900, 2)
        assert second.video_id == "b" and second.auto_discovered and second.moments == 0
        board.ended("a")
        assert [s.video_id for s in board.snapshot()] == ["b"]
        board.clear()
        assert board.snapshot() == ()

    def test_supervisor_keeps_the_board_in_step_with_its_sessions(self) -> None:
        board = LiveBoard(FakeClock())
        stream = make_stream("a", auto=True)
        collector = LiveStreamCollector(
            FakeFinder(), FakeDiscovery([stream]), WatchSettings(StaticWatchlist(()))
        )
        handles: list[Handle] = []

        def start(_: LiveStream) -> Handle:
            handles.append(Handle())
            return handles[-1]

        supervisor = LiveSupervisor(collector, lambda: 2, start, board)
        supervisor.tick()
        assert [s.video_id for s in board.snapshot()] == ["a"]
        handles[0].alive = False
        supervisor.tick()  # the finished session is forgotten, then the live stream restarts
        assert len(handles) == 2
        supervisor.stop_all()
        assert board.snapshot() == ()


class TestSuggestions:
    def make(self) -> tuple[SuggestingDiscovery, InMemoryChannels, FakeDiscovery]:
        repo, inner = InMemoryChannels(), FakeDiscovery([])
        return SuggestingDiscovery(inner, repo, FakeClock(), SequentialIds("s")), repo, inner

    def test_unknown_channel_becomes_a_suggestion_with_a_reason(self) -> None:
        discovery, repo, inner = self.make()
        inner.streams = [make_stream("x", auto=True, viewers=1250)]
        assert discovery.discover() == inner.streams  # the stream is still passed on
        [suggested] = repo.rows.values()
        assert suggested.status is ChannelStatus.SUGGESTED and suggested.channel.auto_discovered
        assert suggested.note == "Live with 1,250 viewers: Live x"

    def test_known_channels_are_never_suggested_again(self) -> None:
        discovery, repo, inner = self.make()
        inner.streams = [make_stream("x", auto=True)]
        discovery.discover()
        [only] = repo.rows.values()
        repo.save(only.ignore())
        discovery.discover()
        assert (
            len(repo.rows) == 1 and next(iter(repo.rows.values())).status is ChannelStatus.IGNORED
        )

    def test_stream_without_a_channel_id_is_skipped(self) -> None:
        discovery, repo, inner = self.make()
        nameless = LiveStream("v", Channel("", "@h", "N", True), "t", True, 5)
        inner.streams = [nameless]
        assert discovery.discover() == [nameless] and not repo.rows

    def test_long_titles_are_shortened(self) -> None:
        stream = LiveStream("v", Channel("UC1", "@a", "A"), "x" * 300, True, 1)
        note = suggestion_note(stream)
        assert note.endswith("…") and len(note) < MAX_NOTE_TITLE + 40


@pytest.fixture
def studio(tmp_path: Path) -> Iterator[Studio]:
    built = build_studio(DemoStudioAdapters(tmp_path, step_s=0.0), demo=True, spa_dir=tmp_path)
    yield built
    built.shutdown()


@pytest.fixture
def api(studio: Studio) -> TestClient:
    return TestClient(studio.app)


class TestApi:
    def test_sessions_lists_what_is_recording(self, api: TestClient) -> None:
        sessions = api.get("/api/v1/sessions").json()
        assert [s["channel_name"] for s in sessions] == ["Mèo Lười Gaming", "Cô Ba Review"]
        assert sessions[0]["moments"] == 1 and sessions[1]["auto_discovered"] is True

    def test_discover_lists_suggestions_and_they_can_be_followed_or_ignored(
        self, api: TestClient
    ) -> None:
        suggested = api.get("/api/v1/channels", params={"status": "suggested"}).json()
        assert {c["name"] for c in suggested} == {"Sóc Nâu Plays", "Chú Tư Bình Luận"}
        assert all(c["note"].startswith("Live with") for c in suggested)
        first, second = suggested
        followed = api.post(f"/api/v1/channels/{first['id']}:follow").json()
        assert followed["status"] == "following"
        ignored = api.post(f"/api/v1/channels/{second['id']}:ignore").json()
        assert ignored["status"] == "ignored"
        assert api.get("/api/v1/channels", params={"status": "suggested"}).json() == []

    def test_an_ignored_channel_cannot_be_ignored_twice(self, api: TestClient) -> None:
        [first, _] = api.get("/api/v1/channels", params={"status": "suggested"}).json()
        api.post(f"/api/v1/channels/{first['id']}:ignore")
        again = api.post(f"/api/v1/channels/{first['id']}:ignore")
        assert again.status_code == 409
