-- 0009: a found video of a followed streamer is scanned without asking (ADR 0011).
ALTER TABLE found_videos ADD COLUMN from_followed INTEGER NOT NULL DEFAULT 0;
