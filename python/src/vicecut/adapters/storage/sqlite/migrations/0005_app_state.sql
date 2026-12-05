-- 0005: small named values the app remembers (setup wizard progress). Not user settings.
CREATE TABLE app_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
