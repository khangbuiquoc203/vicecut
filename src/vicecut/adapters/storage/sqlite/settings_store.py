"""SQLite repository of user settings: one versioned JSON row + the last 50 saved versions."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.application.ports import Clock, SettingsHistoryEntry
from vicecut.domain.app_settings import AppSettings, StaleSettingsError
from vicecut.domain.errors import NotFoundError, VersionConflictError
from vicecut.domain.settings_codec import parse_document, to_document

HISTORY_KEPT = 50
_HISTORY = "SELECT id, version, json, changed_paths, created_at FROM settings_history"


class SqliteSettingsRepository:
    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def exists(self) -> bool:
        with self._db.read() as conn:
            return conn.execute("SELECT 1 FROM settings WHERE id = 1").fetchone() is not None

    def load(self) -> AppSettings:
        with self._db.read() as conn:
            row = conn.execute("SELECT json, version FROM settings WHERE id = 1").fetchone()
        if row is None:
            raise NotFoundError("settings have not been imported yet")
        return parse_document(json.loads(row[0]), int(row[1]))

    def create(self, settings: AppSettings, created_at: datetime) -> None:
        document = _json(settings)
        with self._db.transaction() as conn:
            try:
                conn.execute(
                    "INSERT INTO settings (id, json, version, updated_at) VALUES (1, ?, ?, ?)",
                    (document, settings.version, created_at.isoformat()),
                )
            except sqlite3.IntegrityError as exc:
                raise VersionConflictError("settings already exist") from exc
            _record(conn, settings, ("(imported from config.toml)",), created_at)

    def save(self, settings: AppSettings, expected_version: int, changed: Sequence[str]) -> None:
        now = self._clock.now()
        with self._db.transaction() as conn:
            updated = conn.execute(
                "UPDATE settings SET json = ?, version = ?, updated_at = ? "
                "WHERE id = 1 AND version = ?",
                (_json(settings), settings.version, now.isoformat(), expected_version),
            ).rowcount
            if not updated:
                raise StaleSettingsError(f"settings are no longer at version {expected_version}")
            _record(conn, settings, tuple(changed), now)

    def history(self, limit: int) -> Sequence[SettingsHistoryEntry]:
        with self._db.read() as conn:
            rows = conn.execute(f"{_HISTORY} ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [_entry(row) for row in rows]

    def history_entry(self, entry_id: int) -> SettingsHistoryEntry:
        with self._db.read() as conn:
            row = conn.execute(f"{_HISTORY} WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"no settings history entry {entry_id}")
        return _entry(row)


def _json(settings: AppSettings) -> str:
    return json.dumps(to_document(settings), ensure_ascii=False)


def _record(
    conn: sqlite3.Connection, settings: AppSettings, changed: tuple[str, ...], at: datetime
) -> None:
    conn.execute(
        "INSERT INTO settings_history (version, json, changed_paths, created_at) "
        "VALUES (?, ?, ?, ?)",
        (settings.version, _json(settings), json.dumps(list(changed)), at.isoformat()),
    )
    conn.execute(
        "DELETE FROM settings_history WHERE id NOT IN "
        "(SELECT id FROM settings_history ORDER BY id DESC LIMIT ?)",
        (HISTORY_KEPT,),
    )


def _entry(row: sqlite3.Row) -> SettingsHistoryEntry:
    version = int(row["version"])
    return SettingsHistoryEntry(
        id=int(row["id"]),
        version=version,
        changed_paths=tuple(json.loads(row["changed_paths"])),
        created_at=datetime.fromisoformat(row["created_at"]),
        settings=parse_document(json.loads(row["json"]), version),
    )
