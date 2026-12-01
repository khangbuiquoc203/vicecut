-- 0008: every past video is scanned once (ADR 0011). A finished scan is recorded here; a link to
-- a video in this table is skipped. A failed scan is not recorded, so it can run again.
CREATE TABLE scanned_videos (
    video_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    clips INTEGER NOT NULL,
    scanned_at TEXT NOT NULL
);
