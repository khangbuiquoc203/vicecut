"""Where a job runs: long scans have their own workers, every other job has its own.

With one shared pool of two workers, two long scans (an hour each for a long video) made every
other job wait: a video search, a hook rewrite, a system check, a model download.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

HEAVY_KINDS = frozenset({"scan_vod"})  # ``job_requests.SCAN_VOD``: GPU-heavy and long


class JobPools:
    def __init__(self, workers: int, heavy_kinds: frozenset[str] = HEAVY_KINDS) -> None:
        self._heavy_kinds = heavy_kinds
        self._heavy = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="scan")
        self._light = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="job")

    def submit(self, kind: str, task: Callable[[], None]) -> None:
        pool = self._heavy if kind in self._heavy_kinds else self._light
        pool.submit(task)

    def shutdown(self) -> None:
        for pool in (self._heavy, self._light):
            pool.shutdown(wait=True, cancel_futures=True)
