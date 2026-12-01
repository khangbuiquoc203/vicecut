"""SQLite record of the past videos scanned to the end (ADR 0011)."""

from __future__ import annotations

from datetime import datetime

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.domain.scanned_videos import ScannedVideo


class SqliteScanLog:
    def __init__(self, db: Database) -> None:
        self._db = db

    def find(self, video_id: str) -> ScannedVideo | None:
        sql = "SELECT video_id, title, clips, scanned_at FROM scanned_videos WHERE video_id=?"
        with self._db.read() as conn:
            row = conn.execute(sql, (video_id,)).fetchone()
        if row is None:
            return None
        return ScannedVideo(
            row["video_id"],
            row["title"],
            int(row["clips"]),
            datetime.fromisoformat(row["scanned_at"]),
        )

    def record(self, scan: ScannedVideo) -> None:
        row = (scan.video_id, scan.title, scan.clips, scan.scanned_at.isoformat())
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO scanned_videos (video_id, title, clips, scanned_at) "
                "VALUES (?,?,?,?)",
                row,
            )
