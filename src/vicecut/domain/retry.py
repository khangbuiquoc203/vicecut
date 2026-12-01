"""Retry with exponential backoff and jitter (``RetryPolicy``) and per-key backoff state.

Pure: callers pass the current time and a random number in [0, 1]; nothing here reads the
clock or draws randomness itself.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from vicecut.domain.errors import DomainError


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Delay after the n-th consecutive failure: ``base * multiplier**(n-1)`` capped at
    ``max_delay_s``, spread by ±``jitter`` (a fraction) so clients do not retry in lockstep."""

    base_delay_s: float = 5.0
    multiplier: float = 2.0
    max_delay_s: float = 300.0
    max_attempts: int = 8
    jitter: float = 0.2

    def __post_init__(self) -> None:
        if self.base_delay_s <= 0 or self.max_delay_s < self.base_delay_s:
            raise DomainError("retry delays must satisfy 0 < base_delay_s <= max_delay_s")
        if self.multiplier < 1:
            raise DomainError("retry multiplier must be >= 1")
        if self.max_attempts < 1:
            raise DomainError("max_attempts must be >= 1")
        if not 0 <= self.jitter <= 1:
            raise DomainError("jitter must be a fraction in [0, 1]")

    def delay_s(self, failures: int, random_unit: float) -> float:
        """Seconds to wait after ``failures`` (>= 1) consecutive failures.

        ``random_unit`` in [0, 1] picks a point in the jitter band; 0.5 is the nominal delay.
        """
        if failures < 1:
            raise DomainError("delay is defined after at least one failure")
        if not 0 <= random_unit <= 1:
            raise DomainError("random_unit must be in [0, 1]")
        nominal = self._nominal_delay_s(failures)
        spread = nominal * self.jitter
        return min(self.max_delay_s, nominal - spread + 2 * spread * random_unit)

    def allows_retry(self, attempts: int) -> bool:
        """True while fewer than ``max_attempts`` attempts have been made."""
        return attempts < self.max_attempts

    def _nominal_delay_s(self, failures: int) -> float:
        if self.multiplier == 1:
            return self.base_delay_s
        steps_to_cap = math.log(self.max_delay_s / self.base_delay_s, self.multiplier)
        if failures - 1 >= steps_to_cap:
            return self.max_delay_s
        return float(self.base_delay_s * self.multiplier ** (failures - 1))


@dataclass(frozen=True, slots=True)
class BackoffState:
    """Consecutive failures of one key (channel, recorder…) and when it may be tried again."""

    failures: int = 0
    retry_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.failures < 0:
            raise DomainError("failures must be >= 0")

    def ready(self, now: datetime) -> bool:
        return self.retry_at is None or now >= self.retry_at

    def exhausted(self, policy: RetryPolicy) -> bool:
        return not policy.allows_retry(self.failures)

    def record_failure(
        self, policy: RetryPolicy, now: datetime, random_unit: float
    ) -> BackoffState:
        failures = self.failures + 1
        delay = timedelta(seconds=policy.delay_s(failures, random_unit))
        return BackoffState(failures, now + delay)
