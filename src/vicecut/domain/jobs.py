"""Background job aggregate (scan a VOD, re-render a clip, pull a model...).

Transitions are table-driven: ``JOB_TRANSITIONS[(status, command)]`` is the next status; a pair
missing from the table is an invalid command. Every command returns a new ``Job``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from types import MappingProxyType

from vicecut.domain.errors import DomainError, InvalidTransitionError
from vicecut.domain.progress import JobProgress

INTERRUPTED = "interrupted"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobCommand(StrEnum):
    START = "start"
    REPORT_PROGRESS = "report_progress"
    SUCCEED = "succeed"
    FAIL = "fail"
    CANCEL = "cancel"
    INTERRUPT = "interrupt"


class JobTransitionError(InvalidTransitionError):
    """The command is not allowed in the job's current status."""


FINISHED_STATUSES = frozenset({JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED})

JOB_TRANSITIONS: Mapping[tuple[JobStatus, JobCommand], JobStatus] = MappingProxyType(
    {
        (JobStatus.QUEUED, JobCommand.START): JobStatus.RUNNING,
        (JobStatus.RUNNING, JobCommand.REPORT_PROGRESS): JobStatus.RUNNING,
        (JobStatus.RUNNING, JobCommand.SUCCEED): JobStatus.SUCCEEDED,
        (JobStatus.RUNNING, JobCommand.FAIL): JobStatus.FAILED,
        (JobStatus.QUEUED, JobCommand.CANCEL): JobStatus.CANCELLED,
        (JobStatus.RUNNING, JobCommand.CANCEL): JobStatus.CANCELLED,
        # On process restart nothing in the in-memory pool survives, queued or running.
        (JobStatus.QUEUED, JobCommand.INTERRUPT): JobStatus.FAILED,
        (JobStatus.RUNNING, JobCommand.INTERRUPT): JobStatus.FAILED,
    }
)


@dataclass(frozen=True, slots=True)
class Job:
    """Invariants: progress in [0, 1]; a failed job has an error; a succeeded job is at 1.0."""

    id: str
    kind: str
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    step: str = ""
    error: str | None = None
    result_ref: str | None = None
    detail: JobProgress | None = None  # stages, items and ETA (``progress`` is its overall)

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.kind.strip():
            raise DomainError("job needs an id and a kind")
        if not 0.0 <= self.progress <= 1.0:
            raise DomainError(f"job progress out of range: {self.progress}")
        if self.status is JobStatus.FAILED and not (self.error or "").strip():
            raise DomainError("a failed job needs an error message")
        if self.status is JobStatus.SUCCEEDED and self.progress != 1.0:
            raise DomainError("a succeeded job must be complete")

    @property
    def is_finished(self) -> bool:
        return self.status in FINISHED_STATUSES

    def start(self) -> Job:
        return replace(self, status=self._next(JobCommand.START))

    def report_progress(self, progress: float, step: str) -> Job:
        status = self._next(JobCommand.REPORT_PROGRESS)
        return replace(self, status=status, progress=progress, step=step)

    def report(self, detail: JobProgress) -> Job:
        """A multi-stage progress snapshot: ``progress`` and ``step`` follow it."""
        status = self._next(JobCommand.REPORT_PROGRESS)
        return replace(
            self,
            status=status,
            progress=detail.overall,
            step=detail.detail or self.step,
            detail=detail,
        )

    def with_detail(self, detail: JobProgress | None) -> Job:
        """Attach the final snapshot to a job that is about to finish (any status)."""
        return replace(self, detail=detail)

    def succeed(self, result_ref: str) -> Job:
        status = self._next(JobCommand.SUCCEED)
        return replace(self, status=status, progress=1.0, result_ref=result_ref)

    def fail(self, error: str) -> Job:
        return replace(self, status=self._next(JobCommand.FAIL), error=error)

    def cancel(self) -> Job:
        return replace(self, status=self._next(JobCommand.CANCEL))

    def mark_interrupted(self) -> Job:
        """The process stopped while this job was pending: ``FAILED("interrupted")``."""
        return replace(self, status=self._next(JobCommand.INTERRUPT), error=INTERRUPTED)

    def _next(self, command: JobCommand) -> JobStatus:
        try:
            return JOB_TRANSITIONS[(self.status, command)]
        except KeyError:
            raise JobTransitionError(f"cannot {command} a {self.status} job") from None
