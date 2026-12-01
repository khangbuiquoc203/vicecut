from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.errors import DomainError
from vicecut.domain.jobs import (
    INTERRUPTED,
    JOB_TRANSITIONS,
    Job,
    JobCommand,
    JobStatus,
    JobTransitionError,
)


def new_job() -> Job:
    return Job(id="j1", kind="scan_vod")


class TestJobInvariants:
    def test_new_job_is_queued_with_no_progress(self) -> None:
        job = new_job()
        assert job.status is JobStatus.QUEUED
        assert job.progress == 0.0
        assert not job.is_finished

    @pytest.mark.parametrize("progress", [-0.1, 1.01])
    def test_progress_must_be_a_fraction(self, progress: float) -> None:
        with pytest.raises(DomainError):
            Job(id="j1", kind="scan_vod", progress=progress)

    @pytest.mark.parametrize(("job_id", "kind"), [("", "scan_vod"), ("j1", " ")])
    def test_id_and_kind_are_required(self, job_id: str, kind: str) -> None:
        with pytest.raises(DomainError):
            Job(id=job_id, kind=kind)

    def test_failed_job_needs_an_error(self) -> None:
        with pytest.raises(DomainError):
            Job(id="j1", kind="scan_vod", status=JobStatus.FAILED)

    def test_succeeded_job_is_complete(self) -> None:
        with pytest.raises(DomainError):
            Job(id="j1", kind="scan_vod", status=JobStatus.SUCCEEDED, progress=0.5)


class TestJobLifecycle:
    def test_happy_path(self) -> None:
        job = new_job().start().report_progress(0.4, "transcribing").succeed("clip:42")
        assert job.status is JobStatus.SUCCEEDED
        assert job.progress == 1.0
        assert job.result_ref == "clip:42"
        assert job.is_finished

    def test_progress_updates_step(self) -> None:
        job = new_job().start().report_progress(0.25, "downloading")
        assert (job.progress, job.step) == (0.25, "downloading")

    def test_fail_records_error(self) -> None:
        job = new_job().start().fail("ffmpeg crashed")
        assert job.status is JobStatus.FAILED
        assert job.error == "ffmpeg crashed"

    def test_fail_needs_a_message(self) -> None:
        with pytest.raises(DomainError):
            new_job().start().fail("  ")

    @pytest.mark.parametrize("job", [new_job(), new_job().start()])
    def test_cancel_from_queued_or_running(self, job: Job) -> None:
        assert job.cancel().status is JobStatus.CANCELLED

    @pytest.mark.parametrize("job", [new_job(), new_job().start()])
    def test_interrupted_on_restart(self, job: Job) -> None:
        interrupted = job.mark_interrupted()
        assert interrupted.status is JobStatus.FAILED
        assert interrupted.error == INTERRUPTED

    def test_cannot_progress_before_start(self) -> None:
        with pytest.raises(JobTransitionError):
            new_job().report_progress(0.1, "x")

    def test_finished_job_cannot_restart(self) -> None:
        done = new_job().start().succeed("r")
        with pytest.raises(JobTransitionError):
            done.start()
        assert done.status is JobStatus.SUCCEEDED


COMMANDS: dict[JobCommand, Callable[[Job], Job]] = {
    JobCommand.START: Job.start,
    JobCommand.REPORT_PROGRESS: lambda job: job.report_progress(0.5, "step"),
    JobCommand.SUCCEED: lambda job: job.succeed("ref"),
    JobCommand.FAIL: lambda job: job.fail("boom"),
    JobCommand.CANCEL: Job.cancel,
    JobCommand.INTERRUPT: Job.mark_interrupted,
}


def test_every_command_has_a_method() -> None:
    assert set(COMMANDS) == set(JobCommand)


@given(st.lists(st.sampled_from(list(JobCommand)), max_size=30))
def test_random_command_sequences_follow_the_table(commands: list[JobCommand]) -> None:
    job = new_job()
    for command in commands:
        expected = JOB_TRANSITIONS.get((job.status, command))
        if expected is None:
            before = job
            with pytest.raises(JobTransitionError):
                COMMANDS[command](job)
            assert job == before
            continue
        assert not job.is_finished
        job = COMMANDS[command](job)
        assert job.status is expected
        assert 0.0 <= job.progress <= 1.0
