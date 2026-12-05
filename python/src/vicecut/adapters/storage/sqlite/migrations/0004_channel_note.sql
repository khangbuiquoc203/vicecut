-- 0004: why a channel was suggested by discovery (shown on the Discover page).
ALTER TABLE channels ADD COLUMN note TEXT NOT NULL DEFAULT '';
