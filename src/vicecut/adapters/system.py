"""System clock and ID generation."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class UuidFactory:
    def new_id(self) -> str:
        return uuid.uuid4().hex[:12]


class FixedClock:
    """A clock stopped at one instant: the replayable demo answers the same way on every start."""

    def __init__(self, instant: datetime) -> None:
        self._instant = instant

    def now(self) -> datetime:
        return self._instant


class CountingIds:
    """IDs 000000000001, 000000000002, ...: as long as a real one, and the same on every start."""

    def __init__(self) -> None:
        self._last = 0

    def new_id(self) -> str:
        self._last += 1
        return f"{self._last:012d}"
