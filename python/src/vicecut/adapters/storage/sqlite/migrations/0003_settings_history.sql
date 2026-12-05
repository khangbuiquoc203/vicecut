-- 0003: history of saved settings (Settings > History, revert). The newest 50 rows are kept by
-- SqliteSettingsRepository; `json` is the full settings document at `version`.
CREATE TABLE settings_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version INTEGER NOT NULL CHECK (version >= 1),
    json TEXT NOT NULL CHECK (json_valid(json)),
    changed_paths TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(changed_paths)),
    created_at TEXT NOT NULL
);
CREATE INDEX settings_history_version ON settings_history(version);
