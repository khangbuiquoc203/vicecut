"""Threads for autonomous mode: supervisor loop, clip producer worker, publisher loop.

Graceful shutdown: a stop signal (SIGINT/SIGTERM, SIGBREAK on Windows, or setting the stop event
programmatically) makes the runner enter *stopping*: sessions are told to stop and the runner
waits for sessions and workers at most ``shutdown_timeout_s`` (30 s) before returning.
"""

from __future__ import annotations

import logging
import queue
import signal
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from types import FrameType
from typing import Protocol

from vicecut.application.live import LiveSession, LiveSupervisor
from vicecut.application.ports import MomentProducer
from vicecut.application.publish import PublishService
from vicecut.domain.errors import ViceCutError
from vicecut.domain.models import LiveStream, MomentCandidate

log = logging.getLogger(__name__)

STOP_SIGNAL_NAMES = ("SIGINT", "SIGTERM", "SIGBREAK")  # SIGBREAK = Ctrl+Break, Windows only
SignalHandler = Callable[[int, FrameType | None], None]
SignalRegistrar = Callable[[signal.Signals, SignalHandler], object]


class Joinable(Protocol):
    def join(self, timeout: float) -> None: ...

    def is_alive(self) -> bool: ...


def drain[J: Joinable](
    workers: Sequence[J], timeout_s: float, monotonic: Callable[[], float] = time.monotonic
) -> list[J]:
    """Wait for ``workers`` to finish, at most ``timeout_s`` in total; returns the stragglers."""
    deadline = monotonic() + timeout_s
    for worker in workers:
        worker.join(max(0.0, deadline - monotonic()))
    return [w for w in workers if w.is_alive()]


def install_stop_signals(
    stop: threading.Event, register: SignalRegistrar = signal.signal
) -> list[signal.Signals]:
    """Set ``stop`` on SIGINT/SIGTERM/SIGBREAK (whichever exist). Call from the main thread."""
    available = [signal.Signals[n] for n in STOP_SIGNAL_NAMES if n in signal.Signals.__members__]

    def handler(signum: int, _frame: FrameType | None) -> None:
        log.info("received signal %d, stopping", signum)
        stop.set()

    for signum in available:
        register(signum, handler)
    return available


class ThreadHandle:
    """``SessionHandle`` backed by a daemon thread with its own stop event."""

    def __init__(self, target: Callable[[threading.Event], None], name: str) -> None:
        self._stop = threading.Event()
        self._thread = threading.Thread(target=target, args=(self._stop,), name=name, daemon=True)
        self._thread.start()

    def is_alive(self) -> bool:
        return self._thread.is_alive()

    def stop(self) -> None:
        self._stop.set()

    def join(self, timeout: float) -> None:
        self._thread.join(timeout)


class ThreadSessionStarter:
    def __init__(self, session: LiveSession) -> None:
        self._session = session

    def __call__(self, stream: LiveStream) -> ThreadHandle:
        return ThreadHandle(
            lambda stop: self._session.run(stream, stop), name=f"session-{stream.video_id}"
        )


@dataclass(frozen=True, slots=True)
class RunnerSettings:
    poll_interval_s: float
    publish_interval_s: float
    shutdown_timeout_s: float = 30.0
    record_live: bool = True  # ``live.enabled``: off, only past videos are scanned (ADR 0011)


def _nothing() -> None:
    """Default ``on_stopping`` hook."""


class AutonomousRunner:
    def __init__(
        self,
        candidates: queue.Queue[MomentCandidate],
        producer: MomentProducer,
        publish_service: PublishService,
        maintain_recording: Callable[[str], None],
        settings: Callable[[], RunnerSettings],
    ) -> None:
        self._candidates = candidates
        self._producer = producer
        self._publish = publish_service
        self._maintain_recording = maintain_recording  # watchdog + retention, per live video
        self._settings = settings  # read every loop: intervals apply without a restart

    def run(
        self,
        supervisor: LiveSupervisor,
        stop: threading.Event,
        on_stopping: Callable[[], None] = _nothing,
    ) -> None:
        """Run until ``stop`` is set, then shut down gracefully (``on_stopping`` is called first,
        e.g. to publish the engine's STOPPING state)."""
        workers = [
            threading.Thread(target=self._produce_loop, args=(stop,), name="producer", daemon=True),
            threading.Thread(
                target=self._publish_loop, args=(stop,), name="publisher", daemon=True
            ),
        ]
        for worker in workers:
            worker.start()
        try:
            while not stop.is_set():
                self.supervise_once(supervisor)
                stop.wait(self._settings().poll_interval_s)
        finally:
            stop.set()
            self._shutdown(supervisor, workers, on_stopping)

    def supervise_once(self, supervisor: LiveSupervisor) -> None:
        """One supervisor tick, then recording maintenance for every active stream. With live
        recording switched off, nothing is checked and running recordings stop."""
        if not self._settings().record_live:
            if supervisor.active_video_ids:
                drain(supervisor.stop_all(), self._settings().shutdown_timeout_s)
                log.info("live recording is off: recordings stopped")
            return
        _guard("supervisor tick", supervisor.tick)
        for video_id in supervisor.active_video_ids:
            _guard("recording maintenance", partial(self._maintain_recording, video_id))
        log.info("watching %d live streams", len(supervisor.active_video_ids))

    def _shutdown(
        self,
        supervisor: LiveSupervisor,
        workers: Sequence[threading.Thread],
        on_stopping: Callable[[], None],
    ) -> None:
        log.info("engine stopping")
        _guard("on_stopping", on_stopping)
        sessions = supervisor.stop_all()
        pending: list[Joinable] = [*sessions, *workers]
        stragglers = drain(pending, self._settings().shutdown_timeout_s)
        if stragglers:
            log.warning("shutdown timed out; %d workers still running", len(stragglers))
        log.info("engine stopped")

    def _produce_loop(self, stop: threading.Event) -> None:
        while not stop.is_set():
            try:
                candidate = self._candidates.get(timeout=1)
            except queue.Empty:
                continue
            _guard(f"produce {candidate.id}", partial(self._produce_one, candidate))

    def _produce_one(self, candidate: MomentCandidate) -> None:
        produced = self._producer.produce(candidate)
        if produced is not None:
            publication = self._publish.enqueue(produced)
            log.info(
                "clip ready %s → %s (%s)",
                produced.clip.path,
                publication.account,
                publication.status,
            )

    def _publish_loop(self, stop: threading.Event) -> None:
        while not stop.is_set():
            _guard("publish", self._publish.publish_due)
            stop.wait(self._settings().publish_interval_s)


def _guard(what: str, action: Callable[[], object]) -> None:
    """Top-level guard for worker loops: one failure must not kill the whole bot."""
    try:
        action()
    except ViceCutError as exc:
        log.warning("%s failed: %s", what, exc)
    except Exception:  # last-resort guard; logged with traceback
        log.exception("%s crashed", what)
