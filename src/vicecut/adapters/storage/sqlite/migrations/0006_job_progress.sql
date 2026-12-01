-- 0006: multi-stage job progress snapshot and a short per-job log.
ALTER TABLE jobs ADD COLUMN progress_json TEXT;

CREATE TABLE job_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL,
    at TEXT NOT NULL,
    message TEXT NOT NULL
);
CREATE INDEX job_events_by_job ON job_events (job_id, seq);
