"""Read models for Studio (CQRS-lite): plain SQL straight into UI-shaped DTOs."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.application.queries import (
    ChannelListItem,
    ClipDetail,
    ClipFilter,
    ClipListItem,
    DashboardSummary,
    PublicationItem,
    SourceQuality,
)
from vicecut.domain.errors import NotFoundError

_CLIP_COLUMNS = (
    "c.moment_id, c.hook, m.channel_name, c.status, c.viral_score, c.duration_s, c.layout, "
    "m.created_at, c.path"
)
_FROM = "FROM clips c LEFT JOIN moments m ON m.id = c.moment_id"
_COUNTS = {
    "clips_total": "SELECT COUNT(*) FROM clips",
    "pending_review": "SELECT COUNT(*) FROM clips WHERE status IN ('rendered','pending_review')",
    "scheduled": "SELECT COUNT(*) FROM clips WHERE status IN ('approved','scheduled','publishing')",
    "published": "SELECT COUNT(*) FROM clips WHERE status = 'published'",
    "failed_publications": "SELECT COUNT(*) FROM publications WHERE status = 'failed'",
    "rejected": "SELECT COUNT(*) FROM clips WHERE status IN ('rejected','rejected_auto')",
}


# One row per source that ever scored a region (keys ``score.<source>`` in ``moments.signals``).
_SOURCE_QUALITY = """
SELECT substr(j.key, 7) AS source,
       COUNT(*) AS proposed,
       COALESCE(SUM(m.status = 'rendered'
                    OR (m.status = 'rejected' AND m.reason LIKE 'not among the best%')),
                0) AS passed,
       COALESCE(SUM(c.status IN ('approved', 'scheduled', 'publishing', 'published')),
                0) AS approved,
       COALESCE(SUM(c.status = 'rejected'), 0) AS rejected
FROM moments m
JOIN json_each(m.signals) j ON j.key LIKE 'score.%'
LEFT JOIN clips c ON c.moment_id = m.id
GROUP BY source ORDER BY source
"""


class SqliteStudioQueries:
    def __init__(self, db: Database) -> None:
        self._db = db

    def dashboard(self, since: datetime) -> DashboardSummary:
        with self._db.read() as conn:
            counts = {name: int(conn.execute(sql).fetchone()[0]) for name, sql in _COUNTS.items()}
            moments = conn.execute(
                "SELECT COUNT(*) FROM moments WHERE created_at >= ?", (since.isoformat(),)
            ).fetchone()[0]
        return DashboardSummary(moments_24h=int(moments), **counts)

    def moment_source_quality(self) -> Sequence[SourceQuality]:
        with self._db.read() as conn:
            rows = conn.execute(_SOURCE_QUALITY).fetchall()
        return [
            SourceQuality(r["source"], r["proposed"], r["passed"], r["approved"], r["rejected"])
            for r in rows
        ]

    def clips(self, query: ClipFilter) -> Sequence[ClipListItem]:
        where, args = _clip_where(query)
        sql = f"SELECT {_CLIP_COLUMNS} {_FROM} {where} ORDER BY c.rowid DESC LIMIT ?"
        with self._db.read() as conn:
            rows = conn.execute(sql, (*args, query.limit)).fetchall()
        return [_list_item(r) for r in rows]

    def clip(self, clip_id: str) -> ClipDetail:
        sql = (
            f"SELECT {_CLIP_COLUMNS}, c.caption, c.hashtags, c.category, c.reason, m.video_id, "
            f"m.chat_score, m.start_t, m.end_t {_FROM} WHERE c.moment_id = ?"
        )
        with self._db.read() as conn:
            row = conn.execute(sql, (clip_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"no clip {clip_id}")
        return ClipDetail(
            item=_list_item(row),
            caption=row["caption"],
            hashtags=tuple(json.loads(row["hashtags"] or "[]")),
            category=row["category"],
            reason=row["reason"],
            video_id=row["video_id"] or "",
            chat_score=row["chat_score"],
            window_start_s=row["start_t"],
            window_end_s=row["end_t"],
        )

    def clip_media_path(self, clip_id: str) -> str:
        with self._db.read() as conn:
            row = conn.execute("SELECT path FROM clips WHERE moment_id = ?", (clip_id,)).fetchone()
        if row is None or not Path(row[0]).is_file():
            raise NotFoundError(f"no video for clip {clip_id}")
        return str(Path(row[0]).resolve())

    def publications(self, statuses: tuple[str, ...], limit: int) -> Sequence[PublicationItem]:
        where = f"WHERE status IN ({','.join('?' * len(statuses))})" if statuses else ""
        sql = (
            "SELECT id, moment_id, account, status, caption, created_at, published_at, remote_ref, "
            f"error FROM publications {where} ORDER BY created_at DESC LIMIT ?"
        )
        with self._db.read() as conn:
            rows = conn.execute(sql, (*statuses, limit)).fetchall()
        return [_publication(r) for r in rows]

    def channels(self, statuses: tuple[str, ...], since: datetime) -> Sequence[ChannelListItem]:
        where = f"WHERE ch.status IN ({','.join('?' * len(statuses))})" if statuses else ""
        sql = (
            "SELECT ch.id, ch.channel_id, ch.handle, ch.name, ch.status, ch.priority, "
            "ch.auto_discovered, ch.added_at, ch.note, COUNT(c.moment_id) AS clips, "
            "AVG(c.viral_score) AS avg FROM channels ch "
            "LEFT JOIN moments m ON m.created_at >= ? AND (m.channel_name = ch.name "
            "OR m.video_id IN (SELECT video_id FROM found_videos fv "
            "WHERE fv.channel_id = ch.channel_id OR fv.channel_handle = ch.handle)) "
            f"LEFT JOIN clips c ON c.moment_id = m.id {where} GROUP BY ch.id "
            "ORDER BY ch.status = 'blocked', ch.priority DESC, ch.name"
        )
        with self._db.read() as conn:
            rows = conn.execute(sql, (since.isoformat(), *statuses)).fetchall()
        return [_channel(r) for r in rows]


def _channel(row: sqlite3.Row) -> ChannelListItem:
    return ChannelListItem(
        id=row["id"],
        channel_id=row["channel_id"],
        handle=row["handle"],
        name=row["name"],
        status=row["status"],
        priority=int(row["priority"]),
        auto_discovered=bool(row["auto_discovered"]),
        added_at=datetime.fromisoformat(row["added_at"]),
        note=row["note"],
        clips_7d=int(row["clips"]),
        avg_score=round(float(row["avg"]), 1) if row["avg"] is not None else None,
    )


def _clip_where(query: ClipFilter) -> tuple[str, tuple[str, ...]]:
    clauses: list[str] = []
    args: list[str] = []
    if query.statuses:
        clauses.append(f"c.status IN ({','.join('?' * len(query.statuses))})")
        args.extend(query.statuses)
    if query.before:
        clauses.append("c.rowid < (SELECT rowid FROM clips WHERE moment_id = ?)")
        args.append(query.before)
    return ("WHERE " + " AND ".join(clauses) if clauses else ""), tuple(args)


def _list_item(row: sqlite3.Row) -> ClipListItem:
    return ClipListItem(
        id=row["moment_id"],
        hook=row["hook"],
        channel_name=row["channel_name"] or "",
        status=row["status"],
        viral_score=int(row["viral_score"]),
        duration_s=float(row["duration_s"]),
        layout=row["layout"],
        created_at=_time(row["created_at"]),
        has_media=Path(row["path"]).is_file(),
    )


def _publication(row: sqlite3.Row) -> PublicationItem:
    created = _time(row["created_at"])
    return PublicationItem(
        id=row["id"],
        clip_id=row["moment_id"],
        account=row["account"],
        status=row["status"],
        caption=row["caption"],
        created_at=created if created is not None else datetime.min,
        published_at=_time(row["published_at"]),
        remote_ref=row["remote_ref"],
        error=row["error"],
    )


def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None
