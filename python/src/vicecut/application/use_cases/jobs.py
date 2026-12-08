"""Long-running tasks (scan a VOD, rewrite a hook, …) run by ``JobRunner`` on a small thread
pool (Command + Registry). Jobs are persisted, report multi-stage progress as ``job.*`` events and
can be cancelled. Jobs left unfinished by a restart become FAILED ("interrupted")."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, replace
from functools import partial
from typing import Protocol

from vicecut.application.events import IntegrationEvent
from vicecut.application.ports import (
    Clock,
    EventPublisher,
    IdFactory,
    JobLogRepository,
    JobParams,
    JobRecord,
    JobRepository,
)
from vicecut.application.progress import use_progress
from vicecut.application.progress_throttle import ThrottledProgressReporter
from vicecut.application.progress_tracker import ProgressTracker
from vicecut.application.use_cases.job_pools import JobPools, JobScheduler
from vicecut.domain.errors import DomainError, ViceCutError
from vicecut.domain.jobs import INTERRUPTED, Job
from vicecut.domain.progress import ItemStatus, JobLogLine, JobProgress, Metrics, StagePlan
from vicecut.domain.progress_codec import progress_to_dict

log = logging.getLogger(__name__)

SINGLE_STAGE = (StagePlan("run"),)


class JobCancelledError(ViceCutError):
    """Raised inside a handler when the user cancelled its job."""


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self._event.is_set():
            raise JobCancelledError("cancelled by the user")


class ProgressReporter(Protocol):
    def __call__(self, progress: float, step: str) -> None: ...


class JobHandler(Protocol):
    kind: str
    stages: tuple[StagePlan, ...]

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        """Does the work; returns a reference to the result (clip id, count, …)."""
        ...


class JobRegistry:
    def __init__(self, handlers: tuple[JobHandler, ...] = ()) -> None:
        self._handlers = {h.kind: h for h in handlers}

    def register(self, handler: JobHandler) -> None:
        self._handlers[handler.kind] = handler

    def handler(self, kind: str) -> JobHandler:
        if kind not in self._handlers:
            raise DomainError(f"unknown job kind: {kind}")
        return self._handlers[kind]

    def plan(self, kind: str) -> tuple[StagePlan, ...]:
        return self.handler(kind).stages

    @property
    def kinds(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))


@dataclass(frozen=True, slots=True)
class JobRunnerDeps:
    registry: JobRegistry
    repository: JobRepository
    events: EventPublisher
    clock: Clock
    ids: IdFactory
    log: JobLogRepository


class JobRunner:
    def __init__(
        self, deps: JobRunnerDeps, max_workers: int = 2, scheduler: JobScheduler | None = None
    ) -> None:
        self._deps = deps
        self._pools = scheduler or JobPools(max_workers)
        self._tokens: dict[str, CancelToken] = {}
        self._lock = threading.Lock()

    @property
    def clock(self) -> Clock:
        return self._deps.clock

    def plan(self, kind: str) -> tuple[StagePlan, ...]:
        return self._deps.registry.plan(kind)

    def recover(self) -> int:
        """At start-up: jobs a previous process left queued/running are marked interrupted."""
        stale = self._deps.repository.unfinished()
        for record in stale:
            job = record.job.mark_interrupted()
            if job.detail is not None:
                job = job.with_detail(job.detail.failing(INTERRUPTED, self._deps.clock.now()))
            self._save(record, job)
        return len(stale)

    def submit(self, kind: str, params: JobParams) -> JobRecord:
        self._deps.registry.handler(kind)  # unknown kind fails now, not in the thread
        now = self._deps.clock.now()
        record = JobRecord(Job(self._deps.ids.new_id(), kind), dict(params), now, now)
        self._deps.repository.save(record)
        self._publish("job.created", record.job)
        token = CancelToken()
        with self._lock:
            self._tokens[record.job.id] = token
        self._pools.submit(kind, partial(self._run, record, token))
        return record

    def cancel(self, job_id: str) -> None:
        record = self._deps.repository.get(job_id)
        if record.job.is_finished:
            raise DomainError(f"job {job_id} is already finished")
        with self._lock:
            token = self._tokens.get(job_id)
        if token is not None:
            token.cancel()

    def shutdown(self) -> None:
        with self._lock:
            for token in self._tokens.values():
                token.cancel()
        self._pools.shutdown()

    def _run(self, record: JobRecord, token: CancelToken) -> None:
        job = self._save(record, record.job.start())
        reporter = _Reporter(self, record, token)
        try:
            token.raise_if_cancelled()
            with use_progress(reporter):
                result = self._deps.registry.handler(job.kind).run(record.params, reporter, token)
            detail = reporter.tracker.finish()
            job = self._save(record, reporter.job.with_detail(detail).succeed(result))
        except JobCancelledError:
            reporter.note("Cancelled")
            job = self._save(record, reporter.job.cancel())
        except (ViceCutError, OSError) as exc:  # handler failures are recorded, not raised
            log.warning("job %s (%s) failed: %s", job.id, job.kind, exc)
            message = str(exc) or type(exc).__name__
            reporter.note(f"Failed: {message}")
            detail = reporter.tracker.fail(message)
            job = self._save(record, reporter.job.with_detail(detail).fail(message))
        finally:
            with self._lock:
                self._tokens.pop(record.job.id, None)
        self._publish("job.finished", job)

    def save_progress(self, record: JobRecord, job: Job) -> Job:
        saved = self._save(record, job)
        self._publish("job.progress", saved)
        return saved

    def append_log(self, job_id: str, message: str) -> None:
        line = JobLogLine(self._deps.clock.now(), message)
        self._deps.log.append(job_id, line)
        payload = {"job_id": job_id, "at": line.at.isoformat(), "message": message}
        self._deps.events.publish(IntegrationEvent("job.log", payload))

    def _save(self, record: JobRecord, job: Job) -> Job:
        self._deps.repository.save(replace(record, job=job, updated_at=self._deps.clock.now()))
        return job

    def _publish(self, name: str, job: Job) -> None:
        payload: dict[str, object] = {
            "job_id": job.id,
            "kind": job.kind,
            "status": job.status.value,
            "progress": job.progress,
            "step": job.step,
            "error": job.error,
        }
        if job.detail is not None:
            payload["detail"] = progress_to_dict(job.detail)
        self._deps.events.publish(IntegrationEvent(name, payload))


class _JobPublisher:
    """Where the tracker's snapshots go: the job row, the event stream and the job's log."""

    def __init__(self, runner: JobRunner, record: JobRecord) -> None:
        self._runner = runner
        self._record = record
        self.job = record.job.start()

    def publish(self, progress: JobProgress, force: bool) -> None:
        self.job = self._runner.save_progress(self._record, self.job.report(progress))

    def log(self, message: str) -> None:
        self._runner.append_log(self._record.job.id, message)


class _Reporter:
    """What a handler gets: the legacy ``progress(fraction, step)`` callable and a
    ``ProgressSink`` (also installed as the ambient one). Calls that do work first check for a
    cancel, so a cancel stops a download or render at its next progress tick."""

    def __init__(self, runner: JobRunner, record: JobRecord, token: CancelToken) -> None:
        self._token = token
        self._publisher = _JobPublisher(runner, record)
        throttled = ThrottledProgressReporter(self._publisher, runner.clock)
        self.tracker = ProgressTracker(runner.plan(record.job.kind), runner.clock, throttled)

    @property
    def job(self) -> Job:
        return self._publisher.job

    def __call__(self, progress: float, step: str) -> None:
        self._token.raise_if_cancelled()
        self.tracker.legacy(min(max(progress, 0.0), 1.0), step)

    def enter(self, stage: str, detail: str = "") -> None:
        self._token.raise_if_cancelled()
        self.tracker.enter(stage, detail)

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        self._token.raise_if_cancelled()
        self.tracker.update(fraction, detail, metrics)

    def set_total(self, stages: tuple[str, ...], total: int) -> None:
        self.tracker.set_total(stages, total)

    def item_done(self, stage: str) -> None:
        self._token.raise_if_cancelled()
        self.tracker.item_done(stage)

    def complete(self, stage: str) -> None:
        self.tracker.complete(stage)

    def skip(self, stage: str) -> None:
        self.tracker.skip(stage)

    def item(
        self, key: str, status: ItemStatus, label: str | None = None, reason: str | None = None
    ) -> None:
        self.tracker.item(key, status, label, reason)

    def note(self, message: str) -> None:
        self.tracker.note(message)
