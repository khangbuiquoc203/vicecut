"""``ProgressTracker``: turns sink calls into ``JobProgress`` snapshots with an ETA.

One tracker per running job. Every change is handed to a ``ProgressPublisher`` (``force=True`` for
changes that must never be dropped: stage changes, items, the end).
"""

from __future__ import annotations

import threading
from dataclasses import replace
from datetime import datetime
from typing import Protocol

from vicecut.application.ports import Clock
from vicecut.domain.eta import SpeedEstimate
from vicecut.domain.progress import (
    ItemProgress,
    ItemStatus,
    JobProgress,
    Metrics,
    StagePlan,
    StageProgress,
    StageStatus,
)


class ProgressPublisher(Protocol):
    def publish(self, progress: JobProgress, force: bool) -> None: ...

    def log(self, message: str) -> None: ...


class EtaEstimator:
    """Current stage by its own speed, the stages still to come by the seconds one unit of weight
    has cost so far. Stages that take turns clip by clip use the job's overall speed instead."""

    def __init__(self) -> None:
        self._stage: dict[str, SpeedEstimate] = {}
        self._overall = SpeedEstimate()
        self._entered: dict[str, float] = {}
        self._done_seconds = 0.0
        self._done_weight = 0.0

    def entered(self, key: str, t: float) -> None:
        self._entered.setdefault(key, t)

    def finished(self, stage: StageProgress, t: float) -> None:
        started = self._entered.get(stage.key)
        if started is not None and stage.status is StageStatus.DONE:
            self._done_seconds += max(t - started, 0.0)
            self._done_weight += stage.weight

    def estimate(self, progress: JobProgress, t: float) -> float | None:
        self._overall = self._overall.observe(t, progress.overall)
        current = progress.current
        if current is None:
            return None
        if current.items_total is not None:
            return self._overall.seconds_left(progress.overall)
        stage = self._stage.get(current.key, SpeedEstimate()).observe(t, current.fraction)
        self._stage[current.key] = stage
        left = stage.seconds_left(current.fraction)
        if left is None:
            return self._overall.seconds_left(progress.overall)
        return self._with_rest(progress, current, stage, left)

    def _with_rest(
        self, progress: JobProgress, current: StageProgress, stage: SpeedEstimate, left: float
    ) -> float | None:
        rest_weight = sum(
            s.weight * (1.0 - s.counts)
            for s in progress.stages
            if s.key != current.key and s.status not in (StageStatus.SKIPPED, StageStatus.DONE)
        )
        if rest_weight <= 0:
            return left
        per_weight = self._seconds_per_weight(current, stage)
        return None if per_weight is None else left + rest_weight * per_weight

    def _seconds_per_weight(self, current: StageProgress, stage: SpeedEstimate) -> float | None:
        if self._done_weight > 0:
            return self._done_seconds / self._done_weight
        total = stage.seconds_total()
        return None if total is None else total / current.weight


class ProgressTracker:
    """Implements ``ProgressSink`` for one job."""

    def __init__(self, plan: tuple[StagePlan, ...], clock: Clock, publisher: ProgressPublisher):
        self._clock = clock
        self._publisher = publisher
        self._lock = threading.Lock()
        self._eta = EtaEstimator()
        self._inner = 0.0  # fraction of the current item
        self._started: datetime = clock.now()
        self._progress = JobProgress.planned(plan, self._started)

    @property
    def progress(self) -> JobProgress:
        return self._progress

    # -- ProgressSink -------------------------------------------------------------------------

    def enter(self, stage: str, detail: str = "") -> None:
        with self._lock:
            now = self._clock.now()
            text = self._item_text(stage, detail)
            self._inner = 0.0
            self._progress = self._progress.entering(stage, text, now)
            self._eta.entered(stage, self._t(now))
            self._push(force=True)

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        with self._lock:
            current = self._progress.current
            if current is None:
                return
            now = self._clock.now()
            if fraction is not None and current.items_total:
                self._inner = max(self._inner, min(max(fraction, 0.0), 1.0))
                fraction = (current.items_done + self._inner) / current.items_total
            stage = current.advanced(fraction, detail, metrics)
            self._progress = self._progress.with_stage(stage, now)
            self._push(force=False)

    def set_total(self, stages: tuple[str, ...], total: int) -> None:
        with self._lock:
            now = self._clock.now()
            for key in stages:
                stage = self._progress.stage(key)
                self._progress = self._progress.with_stage(
                    stage.with_items(stage.items_done, total), now
                )
            self._push(force=True)

    def item_done(self, stage: str) -> None:
        with self._lock:
            now = self._clock.now()
            current = self._progress.stage(stage)
            self._inner = 0.0
            updated = current.with_items(current.items_done + 1, current.items_total)
            self._progress = self._progress.with_stage(updated, now)
            self._push(force=True)

    def complete(self, stage: str) -> None:
        with self._lock:
            now = self._clock.now()
            current = self._progress.stage(stage)
            if current.status is StageStatus.SKIPPED:
                return  # a stage that was skipped stays skipped
            done = current.finished()
            self._progress = self._progress.with_stage(done, now)
            self._eta.finished(done, self._t(now))
            self._push(force=True)

    def skip(self, stage: str) -> None:
        with self._lock:
            skipped = self._progress.stage(stage).skipped()
            self._progress = self._progress.with_stage(skipped, self._clock.now())
            self._push(force=True)

    def item(
        self, key: str, status: ItemStatus, label: str | None = None, reason: str | None = None
    ) -> None:
        with self._lock:
            now = self._clock.now()
            items = _upsert(self._progress.items, key, status, label, reason)
            self._progress = self._progress.with_items(items, now)
            self._push(force=True)

    def note(self, message: str) -> None:
        self._publisher.log(message)

    # -- the runner's side --------------------------------------------------------------------

    def finish(self) -> JobProgress:
        """The job succeeded."""
        with self._lock:
            self._progress = self._progress.completed(self._clock.now())
            self._publisher.publish(self._progress, True)  # its ETA is 0: nothing to estimate
            return self._progress

    def fail(self, error: str) -> JobProgress:
        with self._lock:
            self._progress = self._progress.failing(error, self._clock.now())
            self._publisher.publish(self._progress, True)
            return self._progress

    def legacy(self, fraction: float, step: str) -> None:
        """``progress(fraction, step)`` for handlers with one unnamed stage."""
        current = self._progress.current
        if current is None:
            self.enter(self._progress.stages[0].key, step)
        self.update(fraction, step)

    # -- internals ----------------------------------------------------------------------------

    def _item_text(self, stage: str, detail: str) -> str:
        current = self._progress.stage(stage)
        if detail and current.items_total:
            position = min(current.items_done + 1, current.items_total)
            return f"{detail} (clip {position}/{current.items_total})"
        return detail

    def _t(self, now: datetime) -> float:
        return (now - self._started).total_seconds()

    def _push(self, force: bool) -> None:
        now = self._clock.now()
        eta = self._eta.estimate(self._progress, self._t(now))
        self._progress = self._progress.with_eta(eta)
        self._publisher.publish(self._progress, force)


def _upsert(
    items: tuple[ItemProgress, ...],
    key: str,
    status: ItemStatus,
    label: str | None,
    reason: str | None,
) -> tuple[ItemProgress, ...]:
    clip_id = key if status is ItemStatus.DONE else None
    for index, existing in enumerate(items):
        if existing.key == key:
            changed = replace(
                existing,
                status=status,
                clip_id=clip_id,
                reason=reason if reason is not None else existing.reason,
            )
            return (*items[:index], changed, *items[index + 1 :])
    return (*items, ItemProgress(key, label or key, status, clip_id, reason))
