"""EngineController (State pattern), JobRunner and the event bus, with fakes only."""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.fakes import FakeClock, SequentialIds
from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.adapters.web.sse import format_event
from vicecut.application.events import IntegrationEvent, engine_state_changed
from vicecut.application.ports import JobParams, JobRecord, SequencedEvent
from vicecut.application.use_cases.engine import EngineController
from vicecut.application.use_cases.jobs import (
    CancelToken,
    JobRegistry,
    JobRunner,
    JobRunnerDeps,
    ProgressReporter,
)
from vicecut.domain.engine import EngineState
from vicecut.domain.errors import (
    DomainError,
    ExternalServiceError,
    InvalidTransitionError,
    NotFoundError,
)
from vicecut.domain.jobs import Job, JobStatus
from vicecut.domain.progress import JobLogLine, StagePlan


@dataclass
class FakeRuntime:
    fail_start: bool = False
    starts: int = 0
    stops: int = 0
    crash: Callable[[str], None] | None = None

    def start(self, on_crash: Callable[[str], None]) -> None:
        if self.fail_start:
            raise ExternalServiceError("ffmpeg missing")
        self.starts += 1
        self.crash = on_crash

    def stop(self, timeout_s: float) -> None:
        self.stops += 1


@dataclass
class RecordingEvents:
    events: list[IntegrationEvent] = field(default_factory=list)
    # Set once a job is over: `JobRunner.shutdown` cancels jobs still running, so a test that
    # wants a job's own outcome waits for this first.
    finished: threading.Event = field(default_factory=threading.Event)

    def publish(self, event: IntegrationEvent) -> None:
        self.events.append(event)
        if event.name == "job.finished":
            self.finished.set()


class TestEngineController:
    def test_start_stop_restart_publish_each_state(self) -> None:
        runtime, events = FakeRuntime(), RecordingEvents()
        engine = EngineController(runtime, events)
        engine.start()
        engine.restart()
        engine.stop()
        states = [e.payload["state"] for e in events.events]
        assert states == ["starting", "running"] * 1 + ["stopping", "stopped"] + [
            "starting",
            "running",
            "stopping",
            "stopped",
        ]
        assert (runtime.starts, runtime.stops) == (2, 2)

    def test_failed_start_and_crash_go_to_error_which_can_be_retried(self) -> None:
        runtime = FakeRuntime(fail_start=True)
        engine = EngineController(runtime, RecordingEvents())
        engine.start()
        assert engine.status() is EngineState.ERROR and "ffmpeg" in engine.detail
        runtime.fail_start = False
        engine.start()
        assert engine.status() is EngineState.RUNNING
        assert runtime.crash is not None
        runtime.crash("network down")
        assert engine.status() is EngineState.ERROR
        engine.stop()  # acknowledge
        assert engine.status() is EngineState.STOPPED

    def test_crash_after_stop_is_ignored(self) -> None:
        runtime = FakeRuntime()
        engine = EngineController(runtime, RecordingEvents())
        engine.start()
        engine.stop()
        assert runtime.crash is not None
        runtime.crash("late")
        assert engine.status() is EngineState.STOPPED

    @given(st.lists(st.sampled_from(["start", "stop", "restart"]), max_size=20))
    def test_any_command_sequence_keeps_a_valid_state(self, commands: list[str]) -> None:
        engine = EngineController(FakeRuntime(), RecordingEvents())
        for command in commands:
            before = engine.status()
            try:
                getattr(engine, command)()
            except InvalidTransitionError:
                assert engine.status() is before
            assert engine.status() in (EngineState.STOPPED, EngineState.RUNNING)


@dataclass
class MemoryJobs:
    records: dict[str, JobRecord] = field(default_factory=dict)

    def save(self, record: JobRecord) -> None:
        self.records[record.job.id] = record

    def get(self, job_id: str) -> JobRecord:
        if job_id not in self.records:
            raise NotFoundError(job_id)
        return self.records[job_id]

    def list_recent(self, limit: int) -> Sequence[JobRecord]:
        return list(self.records.values())[:limit]

    def unfinished(self) -> Sequence[JobRecord]:
        return [r for r in self.records.values() if not r.job.is_finished]


@dataclass
class MemoryJobLog:
    saved: dict[str, list[JobLogLine]] = field(default_factory=dict)

    def append(self, job_id: str, line: JobLogLine) -> None:
        self.saved.setdefault(job_id, []).append(line)

    def lines(self, job_id: str) -> Sequence[JobLogLine]:
        return self.saved.get(job_id, [])


class StepJob:
    kind = "steps"
    stages: tuple[StagePlan, ...] = (StagePlan("run"),)

    def __init__(self, gate: threading.Event | None = None, fail: bool = False) -> None:
        self._gate = gate
        self._fail = fail

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        progress(0.5, "nửa đường")
        if self._gate is not None:
            self._gate.wait(5)
        cancel.raise_if_cancelled()
        if self._fail:
            raise ExternalServiceError("boom")
        return f"done {params['n']}"


def runner(handler: StepJob, repo: MemoryJobs, events: RecordingEvents) -> JobRunner:
    deps = JobRunnerDeps(
        JobRegistry((handler,)), repo, events, FakeClock(), SequentialIds("j"), MemoryJobLog()
    )
    return JobRunner(deps, max_workers=1)


class TestJobRunner:
    def test_success_failure_and_events(self) -> None:
        repo, events = MemoryJobs(), RecordingEvents()
        jobs = runner(StepJob(), repo, events)
        record = jobs.submit("steps", {"n": "1"})
        assert events.finished.wait(5)
        jobs.shutdown()
        done = repo.get(record.job.id).job
        assert (done.status, done.result_ref, done.progress) == (JobStatus.SUCCEEDED, "done 1", 1.0)
        names = [e.name for e in events.events]
        assert names == ["job.created", "job.progress", "job.progress", "job.finished"]
        failing_events = RecordingEvents()
        failing = runner(StepJob(fail=True), MemoryJobs(), failing_events)
        rec = failing.submit("steps", {"n": "2"})
        assert failing_events.finished.wait(5)
        failing.shutdown()
        assert failing._deps.repository.get(rec.job.id).job.error == "boom"

    def test_cancel_running_job_and_reject_unknown_kind(self) -> None:
        gate, repo = threading.Event(), MemoryJobs()
        jobs = runner(StepJob(gate), repo, RecordingEvents())
        record = jobs.submit("steps", {"n": "3"})
        jobs.cancel(record.job.id)
        gate.set()
        jobs.shutdown()
        assert repo.get(record.job.id).job.status is JobStatus.CANCELLED
        with pytest.raises(DomainError):
            jobs.submit("nope", {})
        with pytest.raises(DomainError):
            jobs.cancel(record.job.id)  # finished

    def test_recover_marks_leftovers_interrupted(self) -> None:
        repo = MemoryJobs()
        now = datetime(2026, 1, 1, tzinfo=UTC)
        repo.save(JobRecord(Job("old", "steps", JobStatus.RUNNING, 0.3), {}, now, now))
        jobs = runner(StepJob(), repo, RecordingEvents())
        assert jobs.recover() == 1
        assert repo.get("old").job.error == "interrupted"
        jobs.shutdown()


def test_bus_sequences_isolates_broken_subscribers_and_replays() -> None:
    bus = InMemoryEventBus(history=2)
    seen: list[SequencedEvent] = []

    def broken(_: SequencedEvent) -> None:
        raise RuntimeError("bad subscriber")

    bus.subscribe(broken)
    unsubscribe = bus.subscribe(seen.append)
    for state in ("starting", "running", "stopping"):
        bus.publish(engine_state_changed(state))
    unsubscribe()
    bus.publish(engine_state_changed("stopped"))
    assert [e.seq for e in seen] == [1, 2, 3]
    assert [e.seq for e in bus.since(1)] == [3, 4]  # history keeps the last 2
    text = format_event(seen[0], "2026-01-01T00:00:00+00:00")
    assert text.startswith("id: 1\nevent: engine.state_changed\ndata: ")
    with pytest.raises(DomainError):
        IntegrationEvent("not.an.event")
