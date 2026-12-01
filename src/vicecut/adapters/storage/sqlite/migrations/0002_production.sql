-- 0002: tables for ViceCut Studio.
-- Conventions: timestamps are ISO-8601 TEXT (like 0001), JSON columns are TEXT checked with
-- json_valid(), enum values are the domain's lower-case `.value` strings (not CHECKed here so
-- the domain can evolve them without a migration).

-- Clip state machine (domain/clips.py). Rows exist only after a render, hence the default.
ALTER TABLE clips ADD COLUMN status TEXT NOT NULL DEFAULT 'rendered';
UPDATE clips SET status = 'published'
WHERE moment_id IN (SELECT moment_id FROM publications WHERE status = 'published');
CREATE INDEX clips_status ON clips(status);

-- FollowedChannel aggregate.
CREATE TABLE channels (
    id TEXT PRIMARY KEY,                       -- FollowedChannel id
    channel_id TEXT NOT NULL UNIQUE,           -- YouTube channel id (UC...)
    handle TEXT NOT NULL,
    name TEXT NOT NULL,
    status TEXT NOT NULL,                      -- following|paused|suggested|ignored|blocked
    priority INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
    auto_discovered INTEGER NOT NULL DEFAULT 0 CHECK (auto_discovered IN (0, 1)),
    overrides TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(overrides)),
    stats TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(stats)),
    added_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX channels_status ON channels(status, priority);

-- ClipVersion: one row per render of a clip. The parent is referenced WITHOUT cascade on
-- purpose: SqliteStore.save_clip uses INSERT OR REPLACE, and a cascade would delete the
-- versions on every re-save. Delete versions explicitly before deleting a clip.
CREATE TABLE clip_versions (
    moment_id TEXT NOT NULL REFERENCES clips(moment_id),
    n INTEGER NOT NULL CHECK (n >= 1),
    path TEXT NOT NULL,
    layout TEXT NOT NULL,
    hook TEXT NOT NULL,
    trim_start_s REAL,                         -- NULL = untrimmed
    trim_end_s REAL,
    duration_s REAL NOT NULL CHECK (duration_s >= 0),
    created_at TEXT NOT NULL,
    PRIMARY KEY (moment_id, n)
);

-- Job aggregate (queued|running|succeeded|failed|cancelled).
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    progress REAL NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 1),
    step TEXT NOT NULL DEFAULT '',
    error TEXT,
    result_ref TEXT,
    params TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(params)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX jobs_status ON jobs(status);
CREATE INDEX jobs_created ON jobs(created_at);

-- TikTok accounts. Secrets never live here (SecretVault).
CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,                 -- the `account` used by publications
    method TEXT NOT NULL CHECK (method IN ('browser', 'official')),
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- AppSettings: a single JSON row with an optimistic-locking version. No row = not imported yet.
CREATE TABLE settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    json TEXT NOT NULL CHECK (json_valid(json)),
    version INTEGER NOT NULL CHECK (version >= 0),
    updated_at TEXT
);

-- Integration events for the "recent activity" feed; rows older than 7 days are purged by ts.
CREATE TABLE events_log (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    name TEXT NOT NULL,
    payload TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(payload))
);
CREATE INDEX events_log_ts ON events_log(ts);

-- One row per live/VOD session the engine ran.
CREATE TABLE sessions_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL,
    channel_name TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,                             -- NULL while running
    stats TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(stats))
);
CREATE INDEX sessions_history_video ON sessions_history(video_id);
CREATE INDEX sessions_history_started ON sessions_history(started_at);
