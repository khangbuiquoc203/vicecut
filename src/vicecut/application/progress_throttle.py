"""``ThrottledProgressReporter``: at most two progress publications a second per job.

A change that must not be lost (``force``: a stage changed, an item changed, the job ended) always
goes through; a plain progress tick inside the interval is dropped, because the next one carries
the newer state anyway.
"""

from __future__ import annotations

from datetime import datetime

from vicecut.application.ports import Clock
from vicecut.application.progress_tracker import ProgressPublisher
from vicecut.domain.progress import JobProgress

MIN_INTERVAL_S = 0.5


class ThrottledProgressReporter:
    def __init__(
        self, inner: ProgressPublisher, clock: Clock, min_interval_s: float = MIN_INTERVAL_S
    ) -> None:
        self._inner = inner
        self._clock = clock
        self._interval = min_interval_s
        self._last: datetime | None = None

    def publish(self, progress: JobProgress, force: bool) -> None:
        now = self._clock.now()
        if not force and self._within_interval(now):
            return
        self._last = now
        self._inner.publish(progress, force)

    def _within_interval(self, now: datetime) -> bool:
        return self._last is not None and (now - self._last).total_seconds() < self._interval

    def log(self, message: str) -> None:
        self._inner.log(message)
