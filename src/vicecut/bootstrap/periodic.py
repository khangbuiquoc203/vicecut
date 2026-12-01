"""A task Studio runs on its own every so often (posting, storage cleanup), engine or not."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from vicecut.domain.errors import ViceCutError

log = logging.getLogger(__name__)


class PeriodicTask:
    """Runs ``task`` ``first_after_s`` after ``start``, then every ``interval_s()`` seconds (read
    every time, so a settings change applies without a restart). A failure is logged and the
    next run happens as planned."""

    def __init__(
        self,
        name: str,
        task: Callable[[], object],
        interval_s: Callable[[], float],
        first_after_s: float,
    ) -> None:
        self._name = name
        self._task = task
        self._interval_s = interval_s
        self._first_after_s = first_after_s
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def tick(self) -> None:
        """One run, now."""
        try:
            self._task()
        except ViceCutError as exc:
            log.warning("%s: %s", self._name, exc)
        except Exception:  # last-resort guard: the timer must outlive one bad run
            log.exception("%s crashed", self._name)

    def _run(self) -> None:
        wait = self._first_after_s
        while not self._stop.wait(wait):
            self.tick()
            wait = max(float(self._interval_s()), 1.0)
