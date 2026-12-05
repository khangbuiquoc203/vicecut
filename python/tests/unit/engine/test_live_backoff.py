import threading
from dataclasses import dataclass, field
from datetime import timedelta

from tests.fakes import FakeClock, ListChat, SequentialIds, make_stream
from vicecut.application.detect import FixedDetection, MomentDetector
from vicecut.application.live import (
    ChannelBackoff,
    LiveSession,
    LiveStreamCollector,
    LiveSupervisor,
    StaticWatchlist,
    WatchSettings,
)
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import Channel, LiveStream
from vicecut.domain.retry import RetryPolicy
from vicecut.domain.scoring import ScoringConfig
from vicecut.domain.spike import SpikeConfig

POLICY = RetryPolicy(base_delay_s=60, multiplier=2, max_delay_s=600, jitter=0)


@dataclass
class FlakyFinder:
    """Fails for channels in ``failing``; records every call."""

    live: dict[str, LiveStream] = field(default_factory=dict)
    failing: set[str] = field(default_factory=set)
    calls: list[str] = field(default_factory=list)

    def find_live(self, channel: Channel) -> LiveStream | None:
        self.calls.append(channel.channel_id)
        if channel.channel_id in self.failing:
            raise ExternalServiceError("HTTP Error 429: Too Many Requests")
        return self.live.get(channel.channel_id)


@dataclass
class FlakyDiscovery:
    fail: bool = True
    calls: int = 0

    def discover(self) -> list[LiveStream]:
        self.calls += 1
        if self.fail:
            raise ExternalServiceError("429")
        return [make_stream("found", auto=True, live=True)]


def backoff(clock: FakeClock) -> ChannelBackoff:
    return ChannelBackoff(POLICY, clock, lambda: 0.5)


class TestChannelBackoff:
    def test_failures_back_off_exponentially_and_success_resets(self) -> None:
        clock = FakeClock()
        b = backoff(clock)
        assert b.ready("ch")
        assert b.failed("ch") == clock.now() + timedelta(seconds=60)
        assert not b.ready("ch")
        clock.advance(seconds=60)
        assert b.ready("ch")
        assert b.failed("ch") == clock.now() + timedelta(seconds=120)
        b.succeeded("ch")
        assert b.ready("ch")


class TestCollectorBackoff:
    def test_failing_channel_is_skipped_until_its_backoff_expires(self) -> None:
        clock = FakeClock()
        ok, bad = make_stream("ok", live=True), make_stream("bad", live=True)
        finder = FlakyFinder({ok.channel.channel_id: ok}, failing={bad.channel.channel_id})
        settings = WatchSettings(watchlist=StaticWatchlist((ok.channel, bad.channel)))
        collector = LiveStreamCollector(finder, None, settings, backoff(clock))

        assert [s.video_id for s in collector.live_streams()] == ["ok"]
        assert [s.video_id for s in collector.live_streams()] == ["ok"]
        assert finder.calls.count(bad.channel.channel_id) == 1

        clock.advance(seconds=61)
        finder.failing.clear()
        finder.live[bad.channel.channel_id] = bad
        assert {s.video_id for s in collector.live_streams()} == {"ok", "bad"}

    def test_discovery_failures_back_off(self) -> None:
        clock = FakeClock()
        discovery = FlakyDiscovery()
        collector = LiveStreamCollector(
            FlakyFinder(), discovery, WatchSettings(watchlist=StaticWatchlist(())), backoff(clock)
        )
        assert collector.live_streams() == []
        assert collector.live_streams() == []
        assert discovery.calls == 1
        clock.advance(seconds=60)
        discovery.fail = False
        assert [s.video_id for s in collector.live_streams()] == ["found"]

    def test_without_backoff_every_tick_retries(self) -> None:
        bad = make_stream("bad", live=True)
        finder = FlakyFinder(failing={bad.channel.channel_id})
        collector = LiveStreamCollector(
            finder, None, WatchSettings(watchlist=StaticWatchlist((bad.channel,)))
        )
        collector.live_streams()
        collector.live_streams()
        assert finder.calls.count(bad.channel.channel_id) == 2


@dataclass
class FailingRecorder:
    events: list[str] = field(default_factory=list)

    def start(self, stream: LiveStream) -> None:
        raise ExternalServiceError("no HLS url")

    def stop(self, stream: LiveStream) -> None:
        self.events.append("stop")


def test_session_ends_cleanly_when_recorder_cannot_start() -> None:
    recorder, sunk = FailingRecorder(), []
    detector = MomentDetector(FixedDetection(SpikeConfig(), ScoringConfig()), SequentialIds("m"))
    session = LiveSession(ListChat([]), recorder, detector, sunk.append)
    session.run(make_stream(live=True), threading.Event())
    assert recorder.events == ["stop"]
    assert sunk == []


@dataclass
class JoinableHandle:
    alive: bool = True
    stopped: bool = False

    def is_alive(self) -> bool:
        return self.alive

    def stop(self) -> None:
        self.stopped = True

    def join(self, timeout: float) -> None:
        self.alive = False


def test_stop_all_returns_stopped_handles() -> None:
    stream = make_stream("s", live=True)
    handles: list[JoinableHandle] = []

    def start(_: LiveStream) -> JoinableHandle:
        handles.append(JoinableHandle())
        return handles[-1]

    finder = FlakyFinder({stream.channel.channel_id: stream})
    collector = LiveStreamCollector(
        finder, None, WatchSettings(watchlist=StaticWatchlist((stream.channel,)))
    )
    supervisor = LiveSupervisor(collector, max_sessions=lambda: 2, start_session=start)
    supervisor.tick()
    stopped = supervisor.stop_all()
    assert stopped == handles
    assert handles[0].stopped
    assert supervisor.active_video_ids == frozenset()
