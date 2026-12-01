"""SqliteChannelRepository: round-trip, uniqueness, the engine's watchlist view, list query."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.storage.sqlite import Database
from vicecut.adapters.storage.sqlite.channel_store import SqliteChannelRepository
from vicecut.adapters.storage.sqlite.studio_queries import SqliteStudioQueries
from vicecut.domain.app_settings import SensitivityPreset
from vicecut.domain.channels import ChannelOverrides, ChannelStatus, FollowedChannel
from vicecut.domain.errors import NotFoundError
from vicecut.domain.models import Channel, LayoutKind

ADDED = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)


def followed(cid: str, status: ChannelStatus, priority: int = 3) -> FollowedChannel:
    return FollowedChannel(
        f"id-{cid}", Channel(cid, f"@{cid}", cid.upper()), status, ADDED, priority
    )


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "db.sqlite", FakeClock())
    database.migrate()
    return database


def test_round_trip_update_and_delete(db: Database) -> None:
    repo = SqliteChannelRepository(db, FakeClock())
    overrides = ChannelOverrides(
        auto_publish=True,
        hashtags=("#vn",),
        credit_name="Mèo",
        forced_layout=LayoutKind.CENTER_CROP,
        sensitivity=SensitivityPreset.AGGRESSIVE,
    )
    channel = followed("a", ChannelStatus.FOLLOWING).with_overrides(overrides)
    repo.save(channel)
    assert repo.get(channel.id) == channel
    repo.save(channel.pause())
    assert repo.get(channel.id).status is ChannelStatus.PAUSED
    assert repo.has_youtube_channel("a") and not repo.has_youtube_channel("b")
    assert repo.count() == 1
    repo.delete(channel.id)
    assert repo.count() == 0
    with pytest.raises(NotFoundError):
        repo.get(channel.id)
    with pytest.raises(NotFoundError):
        repo.delete(channel.id)


def test_watchlist_view_and_list_query(db: Database) -> None:
    repo = SqliteChannelRepository(db, FakeClock())
    repo.save(followed("low", ChannelStatus.FOLLOWING, 1))
    repo.save(followed("high", ChannelStatus.FOLLOWING, 5))
    repo.save(followed("paused", ChannelStatus.PAUSED))
    repo.save(followed("bad", ChannelStatus.BLOCKED))
    assert [c.channel_id for c in repo.followed()] == ["high", "low"]
    assert repo.blocked_ids() == frozenset({"bad"})
    queries = SqliteStudioQueries(db)
    listed = queries.channels((), ADDED)
    assert [c.channel_id for c in listed] == ["high", "paused", "low", "bad"]
    assert listed[0].clips_7d == 0 and listed[0].avg_score is None
    assert [c.channel_id for c in queries.channels(("blocked",), ADDED)] == ["bad"]


def test_clips_of_a_followed_channel_count_through_its_found_videos(db: Database) -> None:
    """The clips of a scanned video carry YouTube's channel name ("MixiStyle"), not the name the
    user gave the channel; the found video links them through the channel's handle."""
    SqliteChannelRepository(db, FakeClock()).save(followed("cool", ChannelStatus.FOLLOWING))
    at = ADDED.isoformat()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO found_videos VALUES ('v1', 't', 'UCx', '@cool', 'Cool', 3600, 1, ?, 0, ?,"
            " 'scanned', NULL, 1)",
            (at, at),
        )
        conn.execute(
            "INSERT INTO moments VALUES ('m1', 'v1', 'YouTube Name', 0, 30, 1, '{}', 'rendered',"
            " '', ?)",
            (at,),
        )
        conn.execute(
            "INSERT INTO clips (moment_id, path, duration_s, layout, viral_score, hook, caption, "
            "hashtags, category, reason) "
            "VALUES ('m1', 'c.mp4', 30, 'blur', 7, 'h', 'c', '[]', 'f', 'r')"
        )
    [listed] = SqliteStudioQueries(db).channels((), ADDED)
    assert listed.clips_7d == 1 and listed.avg_score == 7.0
