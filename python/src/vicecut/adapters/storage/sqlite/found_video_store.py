"""SQLite repository of the GTA VI videos found on YouTube (ADR 0008)."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.domain.errors import NotFoundError
from vicecut.domain.found_videos import FoundStatus, FoundVideo
from vicecut.domain.models import Channel

_COLUMNS = (
    "video_id, title, channel_id, channel_handle, channel_name, duration_s, views, "
    "published_at, was_live, found_at, status, scanned_at, from_followed"
)
_PLACEHOLDERS = ",".join("?" * len(_COLUMNS.split(",")))


class SqliteFoundVideoStore:
    def __init__(self, db: Database) -> None:
        self._db = db

    def save(self, video: FoundVideo) -> None:
        row = (
            video.video_id,
            video.title,
            video.channel.channel_id,
            video.channel.handle,
            video.channel.name,
            video.duration_s,
            video.views,
            video.published_at.isoformat(),
            int(video.was_live),
            video.found_at.isoformat(),
            video.status.value,
            video.scanned_at.isoformat() if video.scanned_at else None,
            int(video.from_followed),
        )
        with self._db.transaction() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO found_videos ({_COLUMNS}) VALUES ({_PLACEHOLDERS})", row
            )

    def get(self, video_id: str) -> FoundVideo:
        with self._db.read() as conn:
            sql = f"SELECT {_COLUMNS} FROM found_videos WHERE video_id=?"
            row = conn.execute(sql, (video_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"no found video {video_id}")
        return _video(row)

    def list(self, status: FoundStatus) -> Sequence[FoundVideo]:
        sql = f"SELECT {_COLUMNS} FROM found_videos WHERE status=? ORDER BY published_at DESC"
        with self._db.read() as conn:
            return [_video(row) for row in conn.execute(sql, (status.value,)).fetchall()]

    def known(self, video_id: str) -> bool:
        sql = (
            "SELECT EXISTS (SELECT 1 FROM found_videos WHERE video_id=?) "
            "OR EXISTS (SELECT 1 FROM moments WHERE video_id=?)"
        )
        with self._db.read() as conn:
            return bool(conn.execute(sql, (video_id, video_id)).fetchone()[0])

    def unfinished(self, before: datetime) -> Sequence[FoundVideo]:
        sql = (
            f"SELECT {_COLUMNS} FROM found_videos WHERE status=? AND scanned_at < ? "
            "AND video_id NOT IN (SELECT video_id FROM scanned_videos)"
        )
        args = (FoundStatus.SCANNED.value, before.isoformat())
        with self._db.read() as conn:
            return [_video(row) for row in conn.execute(sql, args).fetchall()]


def _video(row: sqlite3.Row) -> FoundVideo:
    scanned = row["scanned_at"]
    return FoundVideo(
        video_id=row["video_id"],
        title=row["title"],
        channel=Channel(row["channel_id"], row["channel_handle"], row["channel_name"], True),
        duration_s=float(row["duration_s"]),
        views=int(row["views"]),
        published_at=datetime.fromisoformat(row["published_at"]),
        was_live=bool(row["was_live"]),
        found_at=datetime.fromisoformat(row["found_at"]),
        status=FoundStatus(row["status"]),
        scanned_at=datetime.fromisoformat(scanned) if scanned else None,
        from_followed=bool(row["from_followed"]),
    )
