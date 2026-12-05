"""Job snapshots survive a reload; the per-job log keeps only the newest 200 lines."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.storage.sqlite import Database
from vicecut.adapters.storage.sqlite.studio_store import SqliteJobLog, SqliteJobRepository
from vicecut.application.ports import JobRecord
from vicecut.domain.jobs import Job, JobStatus
from vicecut.domain.progress import JOB_LOG_LIMIT, JobLogLine, JobProgress, StagePlan

NOW = datetime(2026, 11, 22, 12, 0, tzinfo=UTC)


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "db.sqlite", FakeClock())
    database.migrate()
    return database


def test_snapshot_round_trips_through_the_jobs_table(db: Database) -> None:
    repo = SqliteJobRepository(db)
    progress = JobProgress.planned((StagePlan("a", 2), StagePlan("b")), NOW).entering("a", "x", NOW)
    job = Job("j1", "scan_vod", JobStatus.RUNNING, 0.25, "x").report(progress.with_eta(30.0))
    repo.save(JobRecord(job, {"url": "u"}, NOW, NOW))
    loaded = repo.get("j1").job
    assert loaded.detail == job.detail and loaded.detail is not None
    assert loaded.detail.eta_s == 30.0 and loaded.progress == job.progress
    assert repo.unfinished()[0].job.detail == job.detail


def test_old_rows_without_a_snapshot_load_with_none(db: Database) -> None:
    repo = SqliteJobRepository(db)
    repo.save(JobRecord(Job("old", "scan_vod"), {}, NOW, NOW))
    assert repo.get("old").job.detail is None


def test_log_keeps_the_newest_lines_oldest_first(db: Database) -> None:
    log = SqliteJobLog(db)
    for i in range(JOB_LOG_LIMIT + 25):
        log.append("j1", JobLogLine(NOW + timedelta(seconds=i), f"line {i}"))
    log.append("other", JobLogLine(NOW, "untouched"))
    lines = log.lines("j1")
    assert len(lines) == JOB_LOG_LIMIT
    assert lines[0].message == "line 25" and lines[-1].message == f"line {JOB_LOG_LIMIT + 24}"
    assert [line.message for line in log.lines("other")] == ["untouched"]
    assert log.lines("missing") == []
