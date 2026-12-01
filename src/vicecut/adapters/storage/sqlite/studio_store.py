"""SQLite repositories for Studio's write side: jobs and clip review status."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.application.ports import JobRecord, ReviewableClip
from vicecut.domain.clips import ClipCopy, ClipStatus
from vicecut.domain.errors import NotFoundError
from vicecut.domain.jobs import Job, JobStatus
from vicecut.domain.models import Verdict
from vicecut.domain.progress import JOB_LOG_LIMIT, JobLogLine, JobProgress
from vicecut.domain.progress_codec import progress_from_dict, progress_to_dict

_JOB_COLUMNS = (
    "id, kind, status, progress, step, error, result_ref, params, created_at, updated_at,"
    " progress_json"
)
_UNFINISHED = (JobStatus.QUEUED.value, JobStatus.RUNNING.value)


class SqliteJobRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def save(self, record: JobRecord) -> None:
        job = record.job
        row = (
            job.id,
            job.kind,
            job.status.value,
            job.progress,
            job.step,
            job.error,
            job.result_ref,
            json.dumps(dict(record.params), ensure_ascii=False),
            record.created_at.isoformat(),
            record.updated_at.isoformat(),
            _detail_json(job),
        )
        with self._db.transaction() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO jobs ({_JOB_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?)", row
            )

    def get(self, job_id: str) -> JobRecord:
        with self._db.read() as conn:
            row = conn.execute(f"SELECT {_JOB_COLUMNS} FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"no job {job_id}")
        return _job_record(row)

    def list_recent(self, limit: int) -> Sequence[JobRecord]:
        sql = f"SELECT {_JOB_COLUMNS} FROM jobs ORDER BY created_at DESC LIMIT ?"
        with self._db.read() as conn:
            return [_job_record(r) for r in conn.execute(sql, (limit,)).fetchall()]

    def unfinished(self) -> Sequence[JobRecord]:
        sql = f"SELECT {_JOB_COLUMNS} FROM jobs WHERE status IN (?, ?)"
        with self._db.read() as conn:
            return [_job_record(r) for r in conn.execute(sql, _UNFINISHED).fetchall()]


class SqliteClipReviewStore:
    def __init__(self, db: Database) -> None:
        self._db = db

    def reviewable(self, moment_id: str) -> ReviewableClip:
        sql = (
            "SELECT c.moment_id, c.status, c.path, c.viral_score, c.hook, c.caption, c.hashtags, "
            "c.category, c.reason, m.video_id, m.channel_name "
            "FROM clips c LEFT JOIN moments m ON m.id = c.moment_id WHERE c.moment_id = ?"
        )
        with self._db.read() as conn:
            row = conn.execute(sql, (moment_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"no clip {moment_id}")
        verdict = Verdict(
            int(row[3]), row[4], row[5], tuple(json.loads(row[6] or "[]")), row[7], row[8]
        )
        return ReviewableClip(
            row[0], ClipStatus(row[1]), row[2], verdict, row[9] or "", row[10] or "streamer"
        )

    def set_status(self, moment_id: str, status: ClipStatus) -> None:
        with self._db.transaction() as conn:
            conn.execute("UPDATE clips SET status=? WHERE moment_id=?", (status.value, moment_id))

    def save_copy(self, moment_id: str, copy: ClipCopy) -> None:
        tags = json.dumps(list(copy.hashtags), ensure_ascii=False)
        with self._db.transaction() as conn:
            conn.execute(
                "UPDATE clips SET caption=?, hashtags=? WHERE moment_id=?",
                (copy.caption, tags, moment_id),
            )


def _detail_json(job: Job) -> str | None:
    return None if job.detail is None else json.dumps(progress_to_dict(job.detail))


def _detail(raw: str | None) -> JobProgress | None:
    return progress_from_dict(json.loads(raw)) if raw else None


class SqliteJobLog:
    """The last ``JOB_LOG_LIMIT`` log lines of each job."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def append(self, job_id: str, line: JobLogLine) -> None:
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO job_events (job_id, at, message) VALUES (?,?,?)",
                (job_id, line.at.isoformat(), line.message),
            )
            conn.execute(
                "DELETE FROM job_events WHERE job_id=? AND seq <= "
                "(SELECT MAX(seq) FROM job_events WHERE job_id=?) - ?",
                (job_id, job_id, JOB_LOG_LIMIT),
            )

    def lines(self, job_id: str) -> Sequence[JobLogLine]:
        sql = "SELECT at, message FROM job_events WHERE job_id=? ORDER BY seq"
        with self._db.read() as conn:
            rows = conn.execute(sql, (job_id,)).fetchall()
        return [JobLogLine(datetime.fromisoformat(r["at"]), r["message"]) for r in rows]


def _job_record(row: sqlite3.Row) -> JobRecord:
    job = Job(
        id=row["id"],
        kind=row["kind"],
        status=JobStatus(row["status"]),
        progress=float(row["progress"]),
        step=row["step"],
        error=row["error"],
        result_ref=row["result_ref"],
        detail=_detail(row["progress_json"]),
    )
    params = {str(k): str(v) for k, v in json.loads(row["params"] or "{}").items()}
    created, updated = (
        datetime.fromisoformat(row["created_at"]),
        datetime.fromisoformat(row["updated_at"]),
    )
    return JobRecord(job, params, created, updated)
