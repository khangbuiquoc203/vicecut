"""SQLite repository of followed channels; also the engine's live ``WatchlistSource``."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.application.ports import Clock
from vicecut.domain.app_settings import SensitivityPreset
from vicecut.domain.channels import ChannelOverrides, ChannelStats, ChannelStatus, FollowedChannel
from vicecut.domain.errors import NotFoundError
from vicecut.domain.models import Channel, LayoutKind

_COLUMNS = (
    "id, channel_id, handle, name, status, priority, auto_discovered, overrides, stats, "
    "added_at, updated_at, note"
)
_PLACEHOLDERS = ",".join("?" * len(_COLUMNS.split(",")))


class SqliteChannelRepository:
    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def save(self, channel: FollowedChannel) -> None:
        row = (
            channel.id,
            channel.channel.channel_id,
            channel.channel.handle,
            channel.channel.name,
            channel.status.value,
            channel.priority,
            int(channel.channel.auto_discovered),
            json.dumps(_overrides_json(channel.overrides), ensure_ascii=False),
            json.dumps(_stats_json(channel.stats_cache)),
            channel.added_at.isoformat(),
            self._clock.now().isoformat(),
            channel.note,
        )
        with self._db.transaction() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO channels ({_COLUMNS}) VALUES ({_PLACEHOLDERS})", row
            )

    def get(self, channel_id: str) -> FollowedChannel:
        with self._db.read() as conn:
            sql = f"SELECT {_COLUMNS} FROM channels WHERE id=?"
            row = conn.execute(sql, (channel_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"no channel {channel_id}")
        return _followed(row)

    def has_youtube_channel(self, youtube_id: str) -> bool:
        with self._db.read() as conn:
            sql = "SELECT 1 FROM channels WHERE channel_id=?"
            return conn.execute(sql, (youtube_id,)).fetchone() is not None

    def count(self) -> int:
        with self._db.read() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0])

    def delete(self, channel_id: str) -> None:
        with self._db.transaction() as conn:
            deleted = conn.execute("DELETE FROM channels WHERE id=?", (channel_id,)).rowcount
        if not deleted:
            raise NotFoundError(f"no channel {channel_id}")

    # --- WatchlistSource ------------------------------------------------------------------

    def followed(self) -> Sequence[Channel]:
        sql = (
            "SELECT channel_id, handle, name, auto_discovered FROM channels "
            "WHERE status=? ORDER BY priority DESC, name"
        )
        with self._db.read() as conn:
            rows = conn.execute(sql, (ChannelStatus.FOLLOWING.value,)).fetchall()
        return [Channel(r[0], r[1], r[2], bool(r[3])) for r in rows]

    def blocked_ids(self) -> frozenset[str]:
        sql = "SELECT channel_id FROM channels WHERE status=?"
        with self._db.read() as conn:
            rows = conn.execute(sql, (ChannelStatus.BLOCKED.value,)).fetchall()
        return frozenset(r[0] for r in rows)


def _followed(row: sqlite3.Row) -> FollowedChannel:
    channel = Channel(row["channel_id"], row["handle"], row["name"], bool(row["auto_discovered"]))
    return FollowedChannel(
        id=row["id"],
        channel=channel,
        status=ChannelStatus(row["status"]),
        added_at=datetime.fromisoformat(row["added_at"]),
        priority=int(row["priority"]),
        overrides=_overrides(json.loads(row["overrides"])),
        stats_cache=ChannelStats(**json.loads(row["stats"])),
        note=row["note"],
    )


def _overrides_json(o: ChannelOverrides) -> dict[str, Any]:
    return {
        "auto_publish": o.auto_publish,
        "hashtags": list(o.hashtags) if o.hashtags is not None else None,
        "credit_name": o.credit_name,
        "forced_layout": o.forced_layout.value if o.forced_layout else None,
        "sensitivity": o.sensitivity.value if o.sensitivity else None,
    }


def _overrides(data: dict[str, Any]) -> ChannelOverrides:
    hashtags, layout, preset = (
        data.get("hashtags"),
        data.get("forced_layout"),
        data.get("sensitivity"),
    )
    return ChannelOverrides(
        auto_publish=data.get("auto_publish"),
        hashtags=tuple(hashtags) if hashtags is not None else None,
        credit_name=data.get("credit_name"),
        forced_layout=LayoutKind(layout) if layout else None,
        sensitivity=SensitivityPreset(preset) if preset else None,
    )


def _stats_json(s: ChannelStats) -> dict[str, Any]:
    return {"clips_7d": s.clips_7d, "avg_score": s.avg_score, "approval_rate": s.approval_rate}
