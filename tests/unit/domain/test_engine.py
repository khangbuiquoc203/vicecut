import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.engine import (
    ENGINE_TRANSITIONS,
    EngineState,
    EngineTransitionError,
    can_transition,
    transition,
)
from vicecut.domain.errors import DomainError


class TestEngineTransitions:
    def test_normal_lifecycle(self) -> None:
        state = EngineState.STOPPED
        for target in (
            EngineState.STARTING,
            EngineState.RUNNING,
            EngineState.STOPPING,
            EngineState.STOPPED,
        ):
            state = transition(state, target)
        assert state is EngineState.STOPPED

    def test_cannot_run_without_starting(self) -> None:
        with pytest.raises(EngineTransitionError):
            transition(EngineState.STOPPED, EngineState.RUNNING)

    def test_error_can_restart_or_reset(self) -> None:
        assert can_transition(EngineState.ERROR, EngineState.STARTING)
        assert can_transition(EngineState.ERROR, EngineState.STOPPED)

    def test_any_active_state_can_fail(self) -> None:
        for state in (EngineState.STARTING, EngineState.RUNNING, EngineState.STOPPING):
            assert transition(state, EngineState.ERROR) is EngineState.ERROR

    def test_error_is_a_domain_error(self) -> None:
        assert issubclass(EngineTransitionError, DomainError)

    def test_every_state_has_an_exit(self) -> None:
        assert set(ENGINE_TRANSITIONS) == set(EngineState)
        assert all(ENGINE_TRANSITIONS[state] for state in EngineState)


@given(st.lists(st.sampled_from(list(EngineState)), max_size=40))
def test_random_requests_follow_the_table(targets: list[EngineState]) -> None:
    state = EngineState.STOPPED
    for target in targets:
        if target in ENGINE_TRANSITIONS[state]:
            assert can_transition(state, target)
            state = transition(state, target)
            assert state is target
        else:
            assert not can_transition(state, target)
            with pytest.raises(EngineTransitionError):
                transition(state, target)
        assert state in EngineState
