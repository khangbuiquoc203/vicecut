"""How long each step of a scan took, summed per step and written to the job log at the end.

Ambient like the progress sink (``progress``): the steps sit in different classes (sources, the
region producer, the scanner) and threading a timer through every port would change all of them
for a measuring concern. Outside a scan nothing is installed and ``timed`` costs nothing.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar


class StepTimes:
    """Thread-safe totals per step, in the order the steps first ran."""

    def __init__(self, clock: Callable[[], float] = time.perf_counter) -> None:
        self.clock = clock
        self._lock = threading.Lock()
        self._totals: dict[str, tuple[float, int]] = {}

    def add(self, step: str, seconds: float) -> None:
        with self._lock:
            total, count = self._totals.get(step, (0.0, 0))
            self._totals[step] = (total + seconds, count + 1)

    def totals(self) -> dict[str, tuple[float, int]]:
        with self._lock:
            return dict(self._totals)

    def summary(self) -> str:
        parts = [
            f"{step} {total:.1f} s" + (f" ({count}×)" if count > 1 else "")
            for step, (total, count) in self.totals().items()
        ]
        return "Time per step: " + (" · ".join(parts) if parts else "nothing measured")


_CURRENT: ContextVar[StepTimes | None] = ContextVar("step_times", default=None)


def current_step_times() -> StepTimes | None:
    return _CURRENT.get()


@contextmanager
def use_step_times(times: StepTimes | None) -> Iterator[None]:
    """Installs ``times`` for the calling context (worker threads install the caller's)."""
    token = _CURRENT.set(times)
    try:
        yield
    finally:
        _CURRENT.reset(token)


@contextmanager
def timed(step: str) -> Iterator[None]:
    """Adds the time spent inside the block to ``step`` (also when the block raises)."""
    times = _CURRENT.get()
    if times is None:
        yield
        return
    started = times.clock()
    try:
        yield
    finally:
        times.add(step, times.clock() - started)
