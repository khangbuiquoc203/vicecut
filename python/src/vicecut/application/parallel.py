"""Waiting on the network for several items at once, using each result as soon as it is ready.

Downloads mostly wait; the work that follows them (transcribing, rating, rendering) uses the GPU
and the CPU. Running the downloads in worker threads while the caller works through finished ones
keeps both busy. Workers report no progress of their own (they would fight over the job's current
stage); the caller reports each result when it uses it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed

from vicecut.application.progress import (
    NullProgress,
    ProgressSink,
    current_progress,
    use_progress,
)
from vicecut.application.step_times import StepTimes, current_step_times, use_step_times
from vicecut.domain.progress import ItemStatus


def in_completion_order[Item, Result](
    items: Sequence[Item], work: Callable[[Item], Result], workers: int
) -> Iterator[tuple[Item, Result]]:
    """``(item, work(item))`` pairs, the first finished first. One worker = one at a time, in order,
    with the caller's progress reporting (nothing runs in another thread). ``work`` must not raise
    for an expected failure: return it as a value. Closing the iterator early (an exception in the
    caller, a cancelled job) drops the items not started yet and does not wait for running ones."""
    if workers <= 1 or len(items) <= 1:
        for item in items:
            yield item, work(item)
        return
    pool = ThreadPoolExecutor(max_workers=min(workers, len(items)))
    times = current_step_times()
    try:
        futures = {pool.submit(_quietly, work, item, times): item for item in items}
        for future in as_completed(futures):
            yield futures[future], future.result()
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _quietly[Item, Result](
    work: Callable[[Item], Result], item: Item, times: StepTimes | None
) -> Result:
    with use_progress(NullProgress()), use_step_times(times):
        return work(item)


def in_parallel[Item, Result](
    items: Sequence[Item], work: Callable[[Item], Result], workers: int
) -> list[Result]:
    """``work`` for every item, ``workers`` at once, results in the items' order: for work that
    waits on the AI (Ollama serves several requests together: 2.3 times the throughput with 4 at
    once, measured 2026-11-29). The workers' notes and item states reach the caller's progress;
    moving the job's stage stays the caller's. ``work`` must not raise for an expected failure."""
    if workers <= 1 or len(items) <= 1:
        return [work(item) for item in items]
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        return list(pool.map(reporting(work), items))


def reporting[Item, Result](work: Callable[[Item], Result]) -> Callable[[Item], Result]:
    """``work`` to run in another thread with the caller's progress (notes, item states, items
    done; not stage moves) and step times, captured now."""
    shared, times = _Shared(current_progress()), current_step_times()

    def run(item: Item) -> Result:
        with use_progress(shared), use_step_times(times):
            return work(item)

    return run


class _Shared(NullProgress):
    """What a worker may report: notes, item states, items done (the tracker is thread-safe)."""

    def __init__(self, sink: ProgressSink) -> None:
        self._sink = sink

    def item(
        self, key: str, status: ItemStatus, label: str | None = None, reason: str | None = None
    ) -> None:
        self._sink.item(key, status, label, reason)

    def item_done(self, stage: str) -> None:
        self._sink.item_done(stage)

    def note(self, message: str) -> None:
        self._sink.note(message)
