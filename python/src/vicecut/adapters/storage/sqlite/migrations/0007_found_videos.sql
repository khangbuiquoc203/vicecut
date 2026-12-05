-- 0007: GTA VI videos found on YouTube, waiting to be scanned (ADR 0008).
CREATE TABLE found_videos (
    video_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    channel_handle TEXT NOT NULL,
    channel_name TEXT NOT NULL,
    duration_s REAL NOT NULL,
    views INTEGER NOT NULL,
    published_at TEXT NOT NULL,
    was_live INTEGER NOT NULL,
    found_at TEXT NOT NULL,
    status TEXT NOT NULL,
    scanned_at TEXT
);
CREATE INDEX found_videos_by_status ON found_videos (status, published_at);
