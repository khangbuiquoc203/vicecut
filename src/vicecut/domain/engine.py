"""Engine lifecycle states and the transitions allowed between them.

``EngineController`` (application) wraps the runner and asks this table before every change.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType

from vicecut.domain.errors import InvalidTransitionError


class EngineState(StrEnum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


class EngineTransitionError(InvalidTransitionError):
    """The engine cannot move from its current state to the requested one."""


ENGINE_TRANSITIONS: Mapping[EngineState, frozenset[EngineState]] = MappingProxyType(
    {
        EngineState.STOPPED: frozenset({EngineState.STARTING}),
        EngineState.STARTING: frozenset(
            {EngineState.RUNNING, EngineState.STOPPING, EngineState.ERROR}
        ),
        EngineState.RUNNING: frozenset({EngineState.STOPPING, EngineState.ERROR}),
        EngineState.STOPPING: frozenset({EngineState.STOPPED, EngineState.ERROR}),
        # From ERROR the user either retries (start again) or acknowledges (back to stopped).
        EngineState.ERROR: frozenset({EngineState.STARTING, EngineState.STOPPED}),
    }
)


def can_transition(current: EngineState, target: EngineState) -> bool:
    return target in ENGINE_TRANSITIONS[current]


def transition(current: EngineState, target: EngineState) -> EngineState:
    """``target`` if the move is allowed, otherwise ``EngineTransitionError``."""
    if not can_transition(current, target):
        raise EngineTransitionError(f"engine cannot go from {current} to {target}")
    return target
