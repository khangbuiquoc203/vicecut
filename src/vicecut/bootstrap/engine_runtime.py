"""The engine threads behind ``EngineController`` (ADR-0006: one process, engine on threads)."""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from typing import TYPE_CHECKING

from vicecut.application.live import LiveSupervisor
from vicecut.bootstrap.runtime import AutonomousRunner, ThreadSessionStarter
from vicecut.domain.errors import ExternalServiceError, ViceCutError
from vicecut.domain.models import MomentCandidate

if TYPE_CHECKING:  # the container imports this module; import it back for typing only
    from vicecut.bootstrap.container import Container

log = logging.getLogger(__name__)
EngineParts = tuple[AutonomousRunner, LiveSupervisor]


class ThreadedEngineRuntime:
    """Builds the runner lazily on start (so a broken config shows up as engine ERROR, not as a
    server that refuses to boot) and runs it on a background thread."""

    def __init__(self, build: Callable[[], EngineParts]) -> None:
        self._build = build
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, on_crash: Callable[[str], None]) -> None:
        try:
            runner, supervisor = self._build()
        except ViceCutError as exc:
            raise ExternalServiceError(f"engine could not start: {exc}") from exc
        self._stop = threading.Event()
        stop = self._stop

        def run() -> None:
            try:
                runner.run(supervisor, stop)
            except Exception as exc:  # report any crash to the controller (ERROR state)
                log.exception("engine thread crashed")
                on_crash(str(exc) or type(exc).__name__)
                return
            if not stop.is_set():
                on_crash("engine stopped unexpectedly")

        self._thread = threading.Thread(target=run, name="engine", daemon=True)
        self._thread.start()

    def stop(self, timeout_s: float) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout_s + 5)
            self._thread = None


class IdleEngineRuntime:
    """Demo mode: the engine "runs" without touching YouTube."""

    def start(self, on_crash: Callable[[str], None]) -> None:
        log.info("demo engine started (no real work)")

    def stop(self, timeout_s: float) -> None:
        log.info("demo engine stopped")


def engine_parts(container_like: Container) -> EngineParts:
    """The same wiring as ``vicecut run``."""
    container_like.ensure_dirs()
    container_like.restart_recorder()  # the buffer takes the current live settings (restart level)
    candidates: queue.Queue[MomentCandidate] = queue.Queue()

    def sink(candidate: MomentCandidate) -> None:
        container_like.live_board.moment_detected(candidate.stream.video_id)
        candidates.put(candidate)

    session = container_like.live_session(sink)
    supervisor = container_like.supervisor(ThreadSessionStarter(session))
    recorder, board = container_like.recorder, container_like.live_board

    def maintain(video_id: str) -> None:
        recorder.maintain(video_id)
        board.buffer_measured(video_id, recorder.buffer_bytes(video_id))

    runner = AutonomousRunner(
        candidates,
        container_like.producer,
        container_like.publish_service,
        maintain,
        container_like.runner_settings,
    )
    return runner, supervisor
