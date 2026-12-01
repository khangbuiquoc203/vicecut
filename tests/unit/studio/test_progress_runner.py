"""Tracker, throttle and job runner with multi-stage progress (fake clock, no sleeping)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

import pytest

from tests.fakes import FakeClock, SequentialIds
from tests.unit.studio.test_use_cases import MemoryJobLog, MemoryJobs, RecordingEvents
from vicecut.application.ports import JobParams, JobRecord
from vicecut.application.progress import current_progress, use_progress
from vicecut.application.progress_throttle import ThrottledProgressReporter
from vicecut.application.progress_tracker import ProgressTracker
from vicecut.application.use_cases.jobs import (
    CancelToken,
    JobRegistry,
    JobRunner,
    JobRunnerDeps,
    ProgressReporter,
)
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.jobs import Job, JobStatus
from vicecut.domain.progress import (
    BYTES_DONE,
    ItemStatus,
    JobProgress,
    StagePlan,
    StageStatus,
)

PLAN = (StagePlan("download", 1), StagePlan("render", 1))


@dataclass
class Collected:
    published: list[tuple[JobProgress, bool]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)

    def publish(self, progress: JobProgress, force: bool) -> None:
        self.published.append((progress, force))

    def log(self, message: str) -> None:
        self.lines.append(message)


def tracker(clock: FakeClock, sink: Collected) -> ProgressTracker:
    return ProgressTracker(PLAN, clock, sink)


class TestThrottle:
    def test_at_most_two_ticks_a_second_but_stage_changes_always_pass(self) -> None:
        clock, inner = FakeClock(), Collected()
        throttled = ThrottledProgressReporter(inner, clock)
        track = ProgressTracker(PLAN, clock, throttled)
        track.enter("download", "go")  # forced
        for _ in range(10):  # ten ticks in the same instant: all dropped
            track.update(0.1)
        clock.advance(milliseconds=600)
        track.update(0.5)  # outside the interval: passes
        track.complete("download")  # forced, even right after
        track.enter("render", "next")  # forced
        forced = [p for p, force in inner.published if force]
        assert len(inner.published) == 4 and len(forced) == 3
        assert inner.published[-1][0].current_stage == "render"

    def test_the_last_state_is_never_lost_when_the_job_ends(self) -> None:
        clock, inner = FakeClock(), Collected()
        track = ProgressTracker(PLAN, clock, ThrottledProgressReporter(inner, clock))
        track.enter("download", "go")
        track.update(0.9)  # dropped by the throttle
        done = track.finish()
        assert inner.published[-1][1] is True
        assert inner.published[-1][0] == done and done.overall == 1.0


class TestTracker:
    def test_items_make_the_stage_fraction_and_the_detail_names_the_clip(self) -> None:
        clock, inner = FakeClock(), Collected()
        track = tracker(clock, inner)
        track.set_total(("download",), 4)
        track.enter("download", "Downloading the section")
        assert track.progress.current is not None
        assert track.progress.current.detail == "Downloading the section (clip 1/4)"
        track.update(0.5)
        assert track.progress.stage("download").fraction == pytest.approx(0.125)
        track.item_done("download")
        track.enter("download", "Downloading the section")
        assert "clip 2/4" in track.progress.stage("download").detail
        assert track.progress.stage("download").items_done == 1
        assert track.progress.stage("download").fraction == pytest.approx(0.25)

    def test_metrics_and_items_and_notes_are_passed_on(self) -> None:
        clock, inner = FakeClock(), Collected()
        track = tracker(clock, inner)
        track.enter("download")
        track.update(0.2, "Downloading", {BYTES_DONE: 5.0})
        track.item("m1", ItemStatus.PENDING, label="12:00")
        track.item("m1", ItemStatus.DONE)
        track.note("hello")
        assert dict(track.progress.stage("download").metrics) == {BYTES_DONE: 5.0}
        assert track.progress.items[0].clip_id == "m1" and inner.lines == ["hello"]

    def test_eta_is_none_until_there_is_enough_history_then_sensible(self) -> None:
        clock, inner = FakeClock(), Collected()
        track = tracker(clock, inner)
        track.enter("download")
        track.update(0.05)
        assert track.progress.eta_s is None  # one sample
        for _ in range(10):
            clock.advance(seconds=1)
            track.update(min(track.progress.stage("download").fraction + 0.05, 1.0))
        eta = track.progress.eta_s
        assert eta is not None
        # download: 0.55 done at 5 %/s -> 9 s left, then "render" (same weight) ~ 20 s of it
        assert 20 < eta < 40

    def test_finish_skips_stages_that_never_ran(self) -> None:
        clock, inner = FakeClock(), Collected()
        track = tracker(clock, inner)
        track.enter("download")
        done = track.finish()
        assert done.stage("download").status is StageStatus.DONE
        assert done.stage("render").status is StageStatus.SKIPPED

    def test_failing_marks_the_current_stage(self) -> None:
        clock, inner = FakeClock(), Collected()
        track = tracker(clock, inner)
        track.enter("render")
        failed = track.fail("ffmpeg exploded")
        assert failed.stage("render").error == "ffmpeg exploded"


def test_ambient_sink_is_a_no_op_outside_a_job_and_scoped_inside() -> None:
    current_progress().update(0.5)  # nothing installed: must not raise
    clock, inner = FakeClock(), Collected()
    track = tracker(clock, inner)
    with use_progress(track):
        current_progress().enter("download", "x")
    assert track.progress.current_stage == "download"
    current_progress().enter("download", "again")  # outside: ignored
    assert track.progress.stage("download").detail == "x"


class ScanLike:
    kind = "scan"
    stages = PLAN

    def __init__(self, gate: threading.Event | None = None, fail: bool = False) -> None:
        self._gate, self._fail = gate, fail

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        sink = current_progress()
        sink.enter("download", "Downloading")
        sink.update(0.5, None, {BYTES_DONE: 1.0})
        sink.note("half way")
        if self._gate is not None:
            self._gate.wait(5)
        cancel.raise_if_cancelled()
        sink.update(0.6)  # raises when cancelled
        if self._fail:
            raise ExternalServiceError("network down")
        sink.complete("download")
        sink.enter("render", "Rendering")
        return "ok"


def runner(handler: ScanLike, jobs: MemoryJobs, log: MemoryJobLog, clock: FakeClock) -> JobRunner:
    deps = JobRunnerDeps(
        JobRegistry((handler,)), jobs, RecordingEvents(), clock, SequentialIds("j"), log
    )
    return JobRunner(deps, max_workers=1)


def test_job_keeps_its_stages_log_and_final_snapshot() -> None:
    jobs, log, clock = MemoryJobs(), MemoryJobLog(), FakeClock()
    job_runner = runner(ScanLike(), jobs, log, clock)
    record = job_runner.submit("scan", {})
    job_runner.shutdown()
    saved = jobs.get(record.job.id).job
    assert saved.status is JobStatus.SUCCEEDED and saved.detail is not None
    assert saved.detail.overall == 1.0
    assert [s.status for s in saved.detail.stages] == [StageStatus.DONE, StageStatus.DONE]
    assert [line.message for line in log.lines(record.job.id)] == ["half way"]


def test_failed_job_shows_which_stage_failed_and_logs_it() -> None:
    jobs, log, clock = MemoryJobs(), MemoryJobLog(), FakeClock()
    job_runner = runner(ScanLike(fail=True), jobs, log, clock)
    record = job_runner.submit("scan", {})
    job_runner.shutdown()
    saved = jobs.get(record.job.id).job
    assert saved.status is JobStatus.FAILED and saved.detail is not None
    assert saved.detail.stage("download").status is StageStatus.FAILED
    assert saved.detail.stage("download").error == "network down"
    assert any("network down" in line.message for line in log.lines(record.job.id))


def test_cancel_stops_at_the_next_progress_tick() -> None:
    gate, jobs, log = threading.Event(), MemoryJobs(), MemoryJobLog()
    job_runner = runner(ScanLike(gate), jobs, log, FakeClock())
    record = job_runner.submit("scan", {})
    job_runner.cancel(record.job.id)
    gate.set()
    job_runner.shutdown()
    saved = jobs.get(record.job.id).job
    assert saved.status is JobStatus.CANCELLED
    assert saved.detail is not None and saved.detail.stage("download").status is StageStatus.RUNNING


def test_restart_marks_the_running_stage_as_interrupted() -> None:
    clock, jobs = FakeClock(), MemoryJobs()
    plan = JobProgress.planned(PLAN, clock.now()).entering("download", "x", clock.now())
    old = Job("old", "scan", JobStatus.RUNNING, 0.3, detail=plan)
    jobs.save(JobRecord(old, {}, clock.now(), clock.now()))
    job_runner = runner(ScanLike(), jobs, MemoryJobLog(), clock)
    assert job_runner.recover() == 1
    saved = jobs.get("old").job
    assert saved.error == "interrupted" and saved.detail is not None
    assert saved.detail.stage("download").status is StageStatus.FAILED
    assert saved.detail.stage("download").error == "interrupted"
    job_runner.shutdown()
