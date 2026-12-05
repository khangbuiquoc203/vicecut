"""Fixtures for `domain/retry.py`: delays to the last bit (``float ** int`` is C's ``pow``,
``math.log(x, b)`` is ``log(x) / log(b)``), the policy's error messages, and the time of the next
try, which ``timedelta(seconds=...)`` rounds to the microsecond."""

from __future__ import annotations

import random
import struct
from datetime import UTC, datetime
from typing import Any

from vicecut.domain.errors import DomainError
from vicecut.domain.retry import BackoffState, RetryPolicy

NOW = datetime(2026, 11, 21, 12, 0, 0, 123456, tzinfo=UTC)
POLICIES: list[dict[str, Any]] = [
    {},
    {"base_delay_s": 1, "multiplier": 2, "max_delay_s": 10, "jitter": 0},
    {"base_delay_s": 3, "multiplier": 1, "max_delay_s": 10, "jitter": 0},
    {"base_delay_s": 10, "multiplier": 2, "max_delay_s": 100, "jitter": 0.2},
    {"base_delay_s": 1, "multiplier": 10, "max_delay_s": 60, "jitter": 0},
    {"base_delay_s": 2, "multiplier": 3, "max_delay_s": 600, "jitter": 0.37},
    {"base_delay_s": 1, "multiplier": 1.7, "max_delay_s": 900, "jitter": 0},
    {"base_delay_s": 0.3, "multiplier": 1.1, "max_delay_s": 7.77, "jitter": 1},
    {"base_delay_s": 5, "multiplier": 2, "max_delay_s": 5, "jitter": 0.5},
    {"base_delay_s": 0.1, "multiplier": 1.0000001, "max_delay_s": 1e6, "jitter": 0.05},
    # Python lets these NaNs through (every comparison with NaN is false): pinned as they behave.
    {"max_delay_s": float("nan")},
    {"base_delay_s": float("nan")},
    {"multiplier": float("nan")},
]
BAD_POLICIES: list[dict[str, Any]] = [
    {"base_delay_s": 0}, {"base_delay_s": -1}, {"base_delay_s": 10, "max_delay_s": 5},
    {"multiplier": 0.5}, {"max_attempts": 0}, {"jitter": -0.1}, {"jitter": 1.5},
    {"base_delay_s": float("nan")}, {"jitter": float("nan")}, {"multiplier": float("nan")},
]  # fmt: skip
FAILURES = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 17, 50, 199, 200, 10_000]
UNITS = [0.0, 0.25, 0.5, 0.75, 1.0, -0.1, 1.1, float("nan"), 0.123456789]


def _bits(x: float) -> str:
    return struct.pack(">d", x).hex()


def _policy_bits(kwargs: dict[str, Any]) -> dict[str, str]:
    return {k: _bits(float(v)) for k, v in kwargs.items()}


def _answer(call: Any) -> dict[str, object]:
    try:
        value = call()
    except DomainError as error:
        return {"error": str(error)}
    except OverflowError:  # `float ** int` past the largest float: Rust refuses with a DomainError
        return {"overflow": True}
    # `min(max_delay_s, ...)` hands back `max_delay_s` itself, an int when given one: same value.
    return {"ok": _bits(float(value)) if isinstance(value, int | float) else value}


def _delays(policy: RetryPolicy) -> list[dict[str, object]]:
    rng = random.Random(7)  # noqa: S311 - test data, not a secret
    units = [*UNITS, *(rng.random() for _ in range(5))]
    return [
        {"failures": f, "unit": _bits(u), **_answer(lambda f=f, u=u: policy.delay_s(f, u))}
        for f in FAILURES
        for u in units
    ]


def _schedule(policy: RetryPolicy) -> list[str | None]:
    state, times = BackoffState(), []
    for unit in (0.5, 0.0, 1.0, 0.3333333333333333, 0.9999999, 0.1234567):
        try:
            state = state.record_failure(policy, NOW, unit)
        except ValueError:  # timedelta(seconds=nan): Rust refuses with a DomainError
            times.append(None)
            continue
        times.append(state.retry_at.isoformat() if state.retry_at else "")
    return times


def retry() -> dict[str, object]:
    good = [RetryPolicy(**kwargs) for kwargs in POLICIES]
    return {
        "now": NOW.isoformat(),
        "policies": [
            {"policy": _policy_bits(kwargs), "delays": _delays(p), "schedule": _schedule(p)}
            for kwargs, p in zip(POLICIES, good, strict=True)
        ],
        "bad_policies": [
            {
                "policy": {k: _bits(float(v)) for k, v in kwargs.items()},
                **_answer(lambda kwargs=kwargs: RetryPolicy(**kwargs) and None),
            }
            for kwargs in BAD_POLICIES
        ],
    }
