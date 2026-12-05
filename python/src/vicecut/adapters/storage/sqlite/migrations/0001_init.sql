-- 0001: the schema ViceCut used before migrations existed (identical, incl. IF NOT EXISTS).
-- Databases that already have these tables but no schema_migrations are marked as having
-- applied this migration without running it (see migrator.py).
CREATE TABLE IF NOT EXISTS moments (
    id TEXT PRIMARY KEY, video_id TEXT NOT NULL, channel_name TEXT NOT NULL,
    start_t REAL NOT NULL, end_t REAL NOT NULL, chat_score REAL NOT NULL,
    signals TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS moments_video ON moments(video_id);
CREATE TABLE IF NOT EXISTS clips (
    moment_id TEXT PRIMARY KEY, path TEXT NOT NULL, duration_s REAL NOT NULL, layout TEXT NOT NULL,
    viral_score INTEGER NOT NULL, hook TEXT NOT NULL, caption TEXT NOT NULL,
    hashtags TEXT NOT NULL, category TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS publications (
    id TEXT PRIMARY KEY, moment_id TEXT NOT NULL, account TEXT NOT NULL, clip_path TEXT NOT NULL,
    caption TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
    published_at TEXT, remote_ref TEXT, error TEXT
);
CREATE INDEX IF NOT EXISTS publications_status ON publications(status);
