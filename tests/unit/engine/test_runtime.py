import queue
import signal
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from tests.fakes import make_stream
from vicecut.application.live import (
    LiveStreamCollector,
    LiveSupervisor,
    StaticWatchlist,
    WatchSettings,
)
from vicecut.bootstrap.runtime import (
    AutonomousRunner,
    RunnerSettings,
    ThreadHandle,
    drain,
    install_stop_signals,
)
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import Channel, LiveStream


@dataclass
class SlowWorker:
    """Joinable that finishes only after ``needs_s`` seconds of (fake) waiting."""

    clock: list[float]
    needs_s: float
    waited: float = 0.0
    timeouts: list[float] = field(default_factory=list)

    def join(self, timeout: float) -> None:
        self.timeouts.append(timeout)
        spent = min(timeout, self.needs_s - self.waited)
        self.waited += spent
        self.clock[0] += spent

    def is_alive(self) -> bool:
        return self.waited < self.needs_s


class TestDrain:
    def test_waits_for_all_within_the_budget(self) -> None:
        clock = [0.0]
        workers = [SlowWorker(clock, 5), SlowWorker(clock, 3)]
        assert drain(workers, 30, lambda: clock[0]) == []
        assert clock[0] == 8

    def test_total_wait_is_capped_and_stragglers_returned(self) -> None:
        clock = [0.0]
        slow, never = SlowWorker(clock, 20), SlowWorker(clock, 1_000)
        late = SlowWorker(clock, 1)
        assert drain([slow, never, late], 30, lambda: clock[0]) == [never, late]
        assert clock[0] == 30
        assert never.timeouts == [10]
        assert late.timeouts == [0.0]


class TestStopSignals:
    def test_registers_available_signals_and_sets_stop(self) -> None:
        handlers: dict[int, Callable[[int, object], None]] = {}
        stop = threading.Event()
        installed = install_stop_signals(stop, handlers.__setitem__)
        assert signal.SIGINT in installed
        assert set(installed) == set(handlers)
        if hasattr(signal, "SIGBREAK"):
            assert signal.SIGBREAK in installed
        handlers[signal.SIGINT](signal.SIGINT, None)
        assert stop.is_set()


@dataclass
class FakeHandle:
    stopped: bool = False
    join_timeouts: list[float] = field(default_factory=list)

    def is_alive(self) -> bool:
        return not self.stopped

    def stop(self) -> None:
        self.stopped = True

    def join(self, timeout: float) -> None:
        self.join_timeouts.append(timeout)


@dataclass
class Finder:
    live: dict[str, LiveStream]

    def find_live(self, channel: Channel) -> LiveStream | None:
        return self.live.get(channel.channel_id)


class StubPublish:
    def publish_due(self) -> list[object]:
        return []


def supervisor_with(handles: list[FakeHandle], *streams: LiveStream) -> LiveSupervisor:
    def start(_: LiveStream) -> FakeHandle:
        handles.append(FakeHandle())
        return handles[-1]

    finder = Finder({s.channel.channel_id: s for s in streams})
    watch = WatchSettings(watchlist=StaticWatchlist(tuple(s.channel for s in streams)))
    return LiveSupervisor(LiveStreamCollector(finder, None, watch), lambda: 4, start)


def runner(
    maintain: Callable[[str], None], timeout_s: float = 30.0, record_live: bool = True
) -> AutonomousRunner:
    settings = RunnerSettings(
        poll_interval_s=60,
        publish_interval_s=60,
        shutdown_timeout_s=timeout_s,
        record_live=record_live,
    )
    return AutonomousRunner(queue.Queue(), object(), StubPublish(), maintain, lambda: settings)


class TestAutonomousRunner:
    def test_supervise_once_starts_sessions_and_maintains_recordings(self) -> None:
        maintained: list[str] = []
        handles: list[FakeHandle] = []
        supervisor = supervisor_with(
            handles, make_stream("a", live=True), make_stream("b", live=True)
        )
        runner(maintained.append).supervise_once(supervisor)
        assert sorted(maintained) == ["a", "b"]
        assert len(handles) == 2

    def test_with_live_recording_off_nothing_is_recorded_and_running_sessions_stop(self) -> None:
        handles: list[FakeHandle] = []
        supervisor = supervisor_with(handles, make_stream("a", live=True))
        supervisor.tick()  # recording when the switch is turned off
        runner(lambda _: None, record_live=False).supervise_once(supervisor)
        assert handles[0].stopped and supervisor.active_video_ids == frozenset()
        runner(lambda _: None, record_live=False).supervise_once(supervisor)
        assert len(handles) == 1  # no new session

    def test_maintenance_failure_does_not_stop_the_tick(self) -> None:
        calls: list[str] = []

        def flaky(video_id: str) -> None:
            calls.append(video_id)
            raise ExternalServiceError("disk")

        supervisor = supervisor_with([], make_stream("a", live=True), make_stream("b", live=True))
        runner(flaky).supervise_once(supervisor)
        assert sorted(calls) == ["a", "b"]

    def test_graceful_shutdown_stops_sessions_and_waits_bounded(self) -> None:
        handles: list[FakeHandle] = []
        supervisor = supervisor_with(handles, make_stream("a", live=True))
        supervisor.tick()
        stop = threading.Event()
        stop.set()
        events: list[str] = []
        runner(lambda _: None, timeout_s=30).run(
            supervisor, stop, lambda: events.append("stopping")
        )
        assert events == ["stopping"]
        assert handles[0].stopped
        assert 0 < handles[0].join_timeouts[0] <= 30
        assert supervisor.active_video_ids == frozenset()


def test_thread_handle_stop_and_join() -> None:
    started = threading.Event()

    def target(stop: threading.Event) -> None:
        started.set()
        stop.wait()

    handle = ThreadHandle(target, "t")
    started.wait()
    assert handle.is_alive()
    handle.stop()
    handle.join(5)
    assert not handle.is_alive()
