"""Which GTA VI videos are suggested, and which ones the autopilot scans first."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import DomainError, InvalidTransitionError
from vicecut.domain.found_videos import (
    FoundStatus,
    FoundVideo,
    VideoFilter,
    VideoHit,
    autopilot_picks,
    scanned_since,
)
from vicecut.domain.models import Channel
from vicecut.domain.settings_videos import VideoSearchSettings

NOW = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
VN = Channel("UC1", "@anhba", "Anh Ba Gaming")


def found(
    video_id: str = "v1",
    *,
    title: str = "GTA 6 tập 1: lần đầu tới Vice City",
    hours_old: float = 10,
    views: int = 10_000,
    minutes: float = 60,
    channel: Channel = VN,
) -> FoundVideo:
    return FoundVideo(
        video_id, title, channel, minutes * 60, views, NOW - timedelta(hours=hours_old), True, NOW
    )


class TestFilter:
    FILTER = VideoFilter(max_age_days=7, min_duration_s=600)

    def test_a_recent_long_vietnamese_gta6_video_is_accepted(self) -> None:
        assert self.FILTER.accepts(found(), NOW)
        assert found().url == "https://www.youtube.com/watch?v=v1"

    @pytest.mark.parametrize(
        "video",
        [
            found(title="GTA 5 RP: một ngày làm cảnh sát"),  # another game
            found(hours_old=24 * 8),  # older than a week
            found(minutes=0.9),  # a Short
            found(title="GTA 6 first time in Vice City", channel=Channel("UC2", "@x", "Gamer")),
        ],
    )
    def test_off_topic_old_short_or_foreign_videos_are_refused(self, video: FoundVideo) -> None:
        assert not self.FILTER.accepts(video, NOW)

    def test_foreign_videos_pass_when_vietnamese_is_not_required(self) -> None:
        english = found(title="GTA 6 first time in Vice City", channel=Channel("UC2", "@x", "G"))
        assert VideoFilter(require_vietnamese=False).accepts(english, NOW)

    def test_a_search_result_without_a_length_is_still_worth_a_look(self) -> None:
        hit = VideoHit("v", "Chơi GTA 6 cùng anh em", VN, 0.0)
        assert self.FILTER.worth_a_look(hit)
        assert not self.FILTER.worth_a_look(replace(hit, duration_s=120.0))

    def test_invalid_records_are_refused(self) -> None:
        with pytest.raises(DomainError):
            found(video_id="")


class TestAutopilot:
    def test_the_most_watched_per_hour_go_first_and_only_new_ones(self) -> None:
        slow = found("slow", views=10_000, hours_old=100)  # 100 views/h
        hot = found("hot", views=5_000, hours_old=2)  # 2,500 views/h
        done = found("done", views=1_000_000).scanned(NOW)
        hidden = found("hidden", views=900_000).dismissed()
        picks = autopilot_picks([slow, hot, done, hidden], NOW, limit=5)
        assert [v.video_id for v in picks] == ["hot", "slow"]
        assert autopilot_picks([slow, hot], NOW, limit=0) == []

    def test_a_brand_new_video_counts_at_least_one_hour(self) -> None:
        assert found(views=600, hours_old=0.1).views_per_hour(NOW) == 600

    def test_the_daily_budget_counts_scans_since_a_moment(self) -> None:
        today = found("a").scanned(NOW)
        yesterday = found("b").scanned(NOW - timedelta(days=1))
        assert scanned_since([today, yesterday, found("c")], NOW - timedelta(hours=1)) == 1
        assert (
            today.status is FoundStatus.SCANNED
            and today.dismissed().status is FoundStatus.DISMISSED
        )


class TestSettings:
    def test_defaults_build_the_filter(self) -> None:
        settings = VideoSearchSettings()
        assert settings.video_filter() == VideoFilter(7.0, 600.0, True)
        assert settings.auto_scan is False and settings.queries
        assert AppSettings().videos == settings


def test_a_dismissed_video_can_be_restored() -> None:
    video = found()
    assert video.dismissed().restored().status is FoundStatus.NEW
    with pytest.raises(InvalidTransitionError):
        video.restored()  # only a dismissed video comes back
