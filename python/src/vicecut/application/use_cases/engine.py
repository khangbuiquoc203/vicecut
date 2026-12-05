"""Use case: start / stop the engine from the UI (State pattern).

Each engine state is a small class that handles only the commands valid in that state; any
other command raises ``InvalidTransitionError`` (HTTP 409). Every move is checked against the
domain transition table and announced as ``engine.state_changed``.
"""

from __future__ import annotations

import logging
import threading

from vicecut.application.events import engine_state_changed
from vicecut.application.ports import EngineRuntime, EventPublisher
from vicecut.domain.engine import EngineState, transition
from vicecut.domain.errors import ExternalServiceError, InvalidTransitionError

log = logging.getLogger(__name__)


class _State:
    state: EngineState

    def start(self, engine: EngineController) -> None:
        raise InvalidTransitionError(f"cannot start the engine while {self.state}")

    def stop(self, engine: EngineController) -> None:
        raise InvalidTransitionError(f"cannot stop the engine while {self.state}")


class _Stopped(_State):
    state = EngineState.STOPPED

    def start(self, engine: EngineController) -> None:
        engine.run_start()


class _Running(_State):
    state = EngineState.RUNNING

    def stop(self, engine: EngineController) -> None:
        engine.run_stop()


class _Errored(_State):
    state = EngineState.ERROR

    def start(self, engine: EngineController) -> None:
        engine.run_start()

    def stop(self, engine: EngineController) -> None:
        engine.move(EngineState.STOPPED)  # acknowledge the error


class _Transitional(_State):
    def __init__(self, state: EngineState) -> None:
        self.state = state


_STATES: dict[EngineState, _State] = {
    EngineState.STOPPED: _Stopped(),
    EngineState.RUNNING: _Running(),
    EngineState.ERROR: _Errored(),
    EngineState.STARTING: _Transitional(EngineState.STARTING),
    EngineState.STOPPING: _Transitional(EngineState.STOPPING),
}


class EngineController:
    def __init__(
        self, runtime: EngineRuntime, events: EventPublisher, stop_timeout_s: float = 30.0
    ) -> None:
        self._runtime = runtime
        self._events = events
        self._stop_timeout_s = stop_timeout_s
        self._state: _State = _STATES[EngineState.STOPPED]
        self._detail = ""
        self._lock = threading.RLock()

    def status(self) -> EngineState:
        return self._state.state

    @property
    def detail(self) -> str:
        """Why the engine is in ERROR (empty otherwise)."""
        return self._detail

    def start(self) -> None:
        with self._lock:
            self._state.start(self)

    def stop(self) -> None:
        with self._lock:
            self._state.stop(self)

    def restart(self) -> None:
        with self._lock:
            if self.status() is EngineState.RUNNING:
                self.stop()
            self.start()

    # --- used by the state classes ---------------------------------------------------------

    def run_start(self) -> None:
        self.move(EngineState.STARTING)
        try:
            self._runtime.start(self._crashed)
        except ExternalServiceError as exc:
            self.move(EngineState.ERROR, str(exc))
            return
        self.move(EngineState.RUNNING)

    def run_stop(self) -> None:
        self.move(EngineState.STOPPING)
        self._runtime.stop(self._stop_timeout_s)
        self.move(EngineState.STOPPED)

    def move(self, target: EngineState, detail: str = "") -> None:
        self._state = _STATES[transition(self._state.state, target)]
        self._detail = detail
        self._events.publish(engine_state_changed(target.value, detail))

    def _crashed(self, reason: str) -> None:
        """Called by the runtime from its own thread when it dies unexpectedly."""
        with self._lock:
            log.error("engine crashed: %s", reason)
            if self.status() in (EngineState.RUNNING, EngineState.STARTING):
                self.move(EngineState.ERROR, reason)
