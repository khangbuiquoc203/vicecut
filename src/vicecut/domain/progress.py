"""Multi-stage job progress (value objects).

A job is a list of stages with weights. ``JobProgress.overall`` is the weighted mean of the stage
fractions, ignoring skipped stages (their weight is shared out again). Everything is immutable:
each change returns a new object. Time never comes from a clock here; callers pass ``at``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType

from vicecut.domain.errors import DomainError

# Known metric names (the UI formats them; unknown names are shown as plain numbers).
BYTES_DONE = "bytes_done"
BYTES_TOTAL = "bytes_total"
BYTES_PER_S = "bytes_per_s"
MESSAGES = "messages"
SECONDS_DONE = "seconds_done"
SECONDS_TOTAL = "seconds_total"
SPEED_X = "speed_x"

Metrics = Mapping[str, float]


class StageStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    SKIPPED = "skipped"
    FAILED = "failed"


class ItemStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    REJECTED = "rejected"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class StagePlan:
    """A stage a kind of job declares up front."""

    key: str
    weight: float = 1.0

    def __post_init__(self) -> None:
        if not self.key.strip() or self.weight <= 0:
            raise DomainError("a stage needs a key and a positive weight")


@dataclass(frozen=True, slots=True)
class StageProgress:
    key: str
    weight: float
    status: StageStatus = StageStatus.PENDING
    fraction: float = 0.0
    detail: str = ""
    items_done: int = 0
    items_total: int | None = None
    metrics: Metrics = field(default_factory=dict)
    error: str | None = None

    def __post_init__(self) -> None:
        if self.weight <= 0 or not 0.0 <= self.fraction <= 1.0:
            raise DomainError(f"stage {self.key}: bad weight or fraction")
        if self.items_done < 0 or (self.items_total is not None and self.items_total < 0):
            raise DomainError(f"stage {self.key}: negative item count")
        object.__setattr__(self, "metrics", MappingProxyType(dict(self.metrics)))

    @property
    def counts(self) -> float:
        """What the stage contributes to ``overall`` (skipped stages are left out by the caller)."""
        return 1.0 if self.status is StageStatus.DONE else self.fraction

    def started(self, detail: str = "") -> StageProgress:
        if self.status in (StageStatus.DONE, StageStatus.SKIPPED, StageStatus.FAILED):
            raise DomainError(f"stage {self.key} is already {self.status}")
        return replace(self, status=StageStatus.RUNNING, detail=detail or self.detail)

    def advanced(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> StageProgress:
        """Progress never goes backwards: a lower ``fraction`` is ignored."""
        new = self.fraction if fraction is None else max(self.fraction, _clamp(fraction))
        return replace(
            self,
            fraction=new,
            detail=self.detail if detail is None else detail,
            metrics=self.metrics if metrics is None else metrics,
        )

    def with_items(self, done: int, total: int | None) -> StageProgress:
        total = None if total is None else max(total, done)
        fraction = self.fraction if not total else max(self.fraction, min(done / total, 1.0))
        return replace(self, items_done=done, items_total=total, fraction=fraction)

    def finished(self) -> StageProgress:
        """Done: whatever was handled is the total (3 clips rendered out of 4 moments tried)."""
        total = None if self.items_total is None else self.items_done
        return replace(self, status=StageStatus.DONE, fraction=1.0, items_total=total)

    def skipped(self) -> StageProgress:
        if self.status is not StageStatus.PENDING:
            raise DomainError(f"only a pending stage can be skipped, {self.key} is {self.status}")
        return replace(self, status=StageStatus.SKIPPED)

    def failed(self, error: str) -> StageProgress:
        return replace(self, status=StageStatus.FAILED, error=error)


@dataclass(frozen=True, slots=True)
class ItemProgress:
    """One unit of a multi-clip job (a candidate moment)."""

    key: str
    label: str
    status: ItemStatus = ItemStatus.PENDING
    clip_id: str | None = None
    reason: str | None = None


JOB_LOG_LIMIT = 200  # lines kept per job


@dataclass(frozen=True, slots=True)
class JobLogLine:
    at: datetime
    message: str


@dataclass(frozen=True, slots=True)
class JobProgress:
    stages: tuple[StageProgress, ...]
    started_at: datetime
    updated_at: datetime
    current_stage: str | None = None
    eta_s: float | None = None
    items: tuple[ItemProgress, ...] = ()

    def __post_init__(self) -> None:
        keys = [s.key for s in self.stages]
        if len(set(keys)) != len(keys):
            raise DomainError("duplicate stage key")
        if self.current_stage is not None and self.current_stage not in keys:
            raise DomainError(f"unknown current stage {self.current_stage}")

    @classmethod
    def planned(cls, plan: tuple[StagePlan, ...], at: datetime) -> JobProgress:
        return cls(tuple(StageProgress(p.key, p.weight) for p in plan), at, at)

    @property
    def overall(self) -> float:
        live = [s for s in self.stages if s.status is not StageStatus.SKIPPED]
        total = sum(s.weight for s in live)
        if total <= 0:
            return 1.0
        return _clamp(sum(s.weight * s.counts for s in live) / total)

    @property
    def current(self) -> StageProgress | None:
        return self.stage(self.current_stage) if self.current_stage else None

    @property
    def detail(self) -> str:
        current = self.current
        return current.detail if current is not None else ""

    def stage(self, key: str) -> StageProgress:
        for stage in self.stages:
            if stage.key == key:
                return stage
        raise DomainError(f"unknown stage {key}")

    def with_stage(self, stage: StageProgress, at: datetime) -> JobProgress:
        stages = tuple(stage if s.key == stage.key else s for s in self.stages)
        return replace(self, stages=stages, updated_at=at)

    def entering(self, key: str, detail: str, at: datetime) -> JobProgress:
        updated = self.stage(key).started(detail)
        return replace(self.with_stage(updated, at), current_stage=key)

    def with_items(self, items: tuple[ItemProgress, ...], at: datetime) -> JobProgress:
        return replace(self, items=items, updated_at=at)

    def with_eta(self, eta_s: float | None) -> JobProgress:
        return replace(self, eta_s=eta_s)

    def completed(self, at: datetime) -> JobProgress:
        """The job succeeded: running stages are done, stages that never ran are skipped."""
        stages = tuple(_settle(s) for s in self.stages)
        return replace(self, stages=stages, current_stage=None, eta_s=0.0, updated_at=at)

    def failing(self, error: str, at: datetime) -> JobProgress:
        """The current stage (or the first unfinished one) failed."""
        key = self.current_stage or next(
            (s.key for s in self.stages if s.status is StageStatus.PENDING), None
        )
        if key is None:
            return replace(self, updated_at=at, eta_s=None)
        failed = self.stage(key).failed(error)
        return replace(self.with_stage(failed, at), current_stage=key, eta_s=None)


def _settle(stage: StageProgress) -> StageProgress:
    if stage.status is StageStatus.PENDING:
        return stage.skipped()
    if stage.status is StageStatus.RUNNING:
        return stage.finished()
    return stage


def _clamp(value: float) -> float:
    return min(max(value, 0.0), 1.0)
