"""Work that waits on the AI runs several at once (Ollama serves 2-4 requests together, 2.3 times
the throughput, 2026-11-29); what the workers report reaches the job, except stage moves."""

from __future__ import annotations

import threading

from tests.unit.test_vod_regions import Notes
from vicecut.application.parallel import in_parallel
from vicecut.application.progress import RATING, current_progress, use_progress
from vicecut.domain.progress import ItemStatus


class Recorder(Notes):
    def __init__(self) -> None:
        super().__init__()
        self.items: list[tuple[str, ItemStatus]] = []
        self.stages: list[str] = []
        self.done: list[str] = []

    def item(
        self, key: str, status: ItemStatus, label: str | None = None, reason: str | None = None
    ) -> None:
        self.items.append((key, status))

    def item_done(self, stage: str) -> None:
        self.done.append(stage)

    def enter(self, stage: str, detail: str = "") -> None:
        self.stages.append(stage)


def test_items_run_together_and_come_back_in_their_order() -> None:
    together = threading.Barrier(3, timeout=5)  # only passes when three run at the same time

    def work(n: int) -> int:
        together.wait()
        return n * 10

    with use_progress(Recorder()):
        assert in_parallel([1, 2, 3], work, 3) == [10, 20, 30]


def test_notes_and_item_states_of_the_workers_reach_the_job_but_not_stage_moves() -> None:
    def work(n: int) -> None:
        progress = current_progress()
        progress.enter(RATING, "Rating")
        progress.item(f"r{n}", ItemStatus.DONE)
        progress.item_done(RATING)
        progress.note(f"region {n} rated")

    recorder = Recorder()
    with use_progress(recorder):
        in_parallel([1, 2], work, 2)
    assert sorted(recorder.lines) == ["region 1 rated", "region 2 rated"]
    assert sorted(recorder.items) == [("r1", ItemStatus.DONE), ("r2", ItemStatus.DONE)]
    assert recorder.done == [RATING, RATING] and recorder.stages == []


def test_one_worker_runs_in_the_callers_thread_with_its_progress() -> None:
    recorder = Recorder()
    with use_progress(recorder):
        in_parallel([1], lambda n: current_progress().enter(RATING), 4)
    assert recorder.stages == [RATING]
