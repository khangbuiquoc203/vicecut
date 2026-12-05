from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.errors import DomainError
from vicecut.domain.retry import BackoffState, RetryPolicy

NOW = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)


class TestRetryPolicy:
    def test_delay_doubles_until_the_cap(self) -> None:
        policy = RetryPolicy(base_delay_s=1, multiplier=2, max_delay_s=10, jitter=0)
        assert [policy.delay_s(n, 0.5) for n in range(1, 7)] == [1, 2, 4, 8, 10, 10]

    def test_constant_policy_with_multiplier_one(self) -> None:
        policy = RetryPolicy(base_delay_s=3, multiplier=1, max_delay_s=10, jitter=0)
        assert policy.delay_s(50, 0.0) == 3

    def test_jitter_spreads_around_nominal(self) -> None:
        policy = RetryPolicy(base_delay_s=10, multiplier=2, max_delay_s=100, jitter=0.2)
        assert policy.delay_s(1, 0.0) == pytest.approx(8)
        assert policy.delay_s(1, 0.5) == pytest.approx(10)
        assert policy.delay_s(1, 1.0) == pytest.approx(12)

    def test_jitter_never_exceeds_max_delay(self) -> None:
        policy = RetryPolicy(base_delay_s=10, multiplier=2, max_delay_s=10, jitter=0.5)
        assert policy.delay_s(3, 1.0) == 10

    def test_huge_failure_count_does_not_overflow(self) -> None:
        policy = RetryPolicy(base_delay_s=1, multiplier=10, max_delay_s=60, jitter=0)
        assert policy.delay_s(10_000, 0.3) == 60

    def test_allows_retry_until_max_attempts(self) -> None:
        policy = RetryPolicy(max_attempts=3)
        assert policy.allows_retry(2)
        assert not policy.allows_retry(3)

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"base_delay_s": 0},
            {"base_delay_s": 10, "max_delay_s": 5},
            {"multiplier": 0.5},
            {"max_attempts": 0},
            {"jitter": -0.1},
            {"jitter": 1.5},
        ],
    )
    def test_rejects_invalid_configuration(self, kwargs: dict[str, Any]) -> None:
        with pytest.raises(DomainError):
            RetryPolicy(**kwargs)

    @pytest.mark.parametrize(("failures", "unit"), [(0, 0.5), (1, -0.1), (1, 1.1)])
    def test_rejects_invalid_delay_arguments(self, failures: int, unit: float) -> None:
        with pytest.raises(DomainError):
            RetryPolicy().delay_s(failures, unit)

    @given(
        failures=st.integers(min_value=1, max_value=500),
        unit=st.floats(min_value=0, max_value=1),
        jitter=st.floats(min_value=0, max_value=1),
    )
    def test_delay_always_within_bounds(self, failures: int, unit: float, jitter: float) -> None:
        policy = RetryPolicy(base_delay_s=2, multiplier=3, max_delay_s=600, jitter=jitter)
        delay = policy.delay_s(failures, unit)
        assert 0 <= delay <= 600

    @given(failures=st.integers(min_value=1, max_value=200))
    def test_nominal_delay_is_non_decreasing(self, failures: int) -> None:
        policy = RetryPolicy(base_delay_s=1, multiplier=1.7, max_delay_s=900, jitter=0)
        assert policy.delay_s(failures + 1, 0.5) >= policy.delay_s(failures, 0.5)


class TestBackoffState:
    def test_fresh_state_is_ready_and_not_exhausted(self) -> None:
        state = BackoffState()
        assert state.ready(NOW)
        assert not state.exhausted(RetryPolicy(max_attempts=1))

    def test_failure_schedules_next_attempt(self) -> None:
        policy = RetryPolicy(base_delay_s=5, multiplier=2, max_delay_s=60, jitter=0)
        state = BackoffState().record_failure(policy, NOW, 0.5).record_failure(policy, NOW, 0.5)
        assert state.failures == 2
        assert state.retry_at == NOW + timedelta(seconds=10)
        assert not state.ready(NOW + timedelta(seconds=9))
        assert state.ready(NOW + timedelta(seconds=10))

    def test_exhausted_after_max_attempts(self) -> None:
        policy = RetryPolicy(max_attempts=2, jitter=0)
        state = BackoffState().record_failure(policy, NOW, 0).record_failure(policy, NOW, 0)
        assert state.exhausted(policy)

    def test_rejects_negative_failures(self) -> None:
        with pytest.raises(DomainError):
            BackoffState(failures=-1)
