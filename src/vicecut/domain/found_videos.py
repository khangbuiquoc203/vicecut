"""GTA VI videos found on YouTube (finished live streams and uploads), waiting to be scanned.

Pure rules: which video is worth suggesting (``VideoFilter``) and which ones the autopilot scans
first (``autopilot_picks``). Times come from the caller; nothing here reads a clock.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum

from vicecut.domain.errors import DomainError, InvalidTransitionError
from vicecut.domain.language import looks_vietnamese
from vicecut.domain.models import Channel
from vicecut.domain.topics import mentions_gta6


class FoundStatus(StrEnum):
    NEW = "new"
    SCANNED = "scanned"
    DISMISSED = "dismissed"
    # YouTube wants a signed-in session (age restriction, bot check): never scanned again on its
    # own; the user may restore it (after adding their cookies) or scan it by link.
    SIGN_IN_REQUIRED = "sign_in_required"


@dataclass(frozen=True, slots=True)
class VideoHit:
    """What a search result says about a video (cheap: no extra request)."""

    video_id: str
    title: str
    channel: Channel
    duration_s: float
    views: int = 0
    from_followed: bool = False  # a video of a streamer the user follows


@dataclass(frozen=True, slots=True)
class FoundVideo:
    video_id: str
    title: str
    channel: Channel
    duration_s: float
    views: int
    published_at: datetime
    was_live: bool
    found_at: datetime
    status: FoundStatus = FoundStatus.NEW
    scanned_at: datetime | None = None
    from_followed: bool = False  # scanned without asking (``videos.scan_followed``)

    def __post_init__(self) -> None:
        if not self.video_id or self.duration_s < 0 or self.views < 0:
            raise DomainError(f"invalid found video {self.video_id!r}")

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"

    def views_per_hour(self, now: datetime) -> float:
        hours = max((now - self.published_at).total_seconds() / 3600, 1.0)
        return self.views / hours

    def scanned(self, at: datetime) -> FoundVideo:
        return replace(self, status=FoundStatus.SCANNED, scanned_at=at)

    def dismissed(self) -> FoundVideo:
        return replace(self, status=FoundStatus.DISMISSED)

    def needs_sign_in(self) -> FoundVideo:
        return replace(self, status=FoundStatus.SIGN_IN_REQUIRED)

    def restored(self) -> FoundVideo:
        """Undo a dismiss, or try a sign-in video again: it waits for a decision again."""
        if self.status not in (FoundStatus.DISMISSED, FoundStatus.SIGN_IN_REQUIRED):
            raise InvalidTransitionError(f"video {self.video_id} is not set aside")
        return replace(self, status=FoundStatus.NEW)


@dataclass(frozen=True, slots=True)
class VideoFilter:
    max_age_days: float = 7.0
    min_duration_s: float = 600.0
    require_vietnamese: bool = True

    def worth_a_look(self, hit: VideoHit) -> bool:
        """The checks a search result allows, before asking YouTube for the details."""
        about_gta6 = mentions_gta6(hit.title)
        vietnamese = looks_vietnamese(f"{hit.title} {hit.channel.name}")
        # a search result may not know the length (0): the details decide then
        long_enough = hit.duration_s == 0 or hit.duration_s >= self.min_duration_s
        return about_gta6 and long_enough and (vietnamese or not self.require_vietnamese)

    def accepts(self, video: FoundVideo, now: datetime) -> bool:
        recent = now - video.published_at <= timedelta(days=self.max_age_days)
        hit = VideoHit(video.video_id, video.title, video.channel, video.duration_s, video.views)
        return recent and video.duration_s >= self.min_duration_s and self.worth_a_look(hit)


def autopilot_picks(videos: Sequence[FoundVideo], now: datetime, limit: int) -> list[FoundVideo]:
    """The new videos the autopilot scans first: the most watched per hour since upload."""
    fresh = [v for v in videos if v.status is FoundStatus.NEW]
    ranked = sorted(fresh, key=lambda v: v.views_per_hour(now), reverse=True)
    return ranked[: max(limit, 0)]


def followed_picks(videos: Sequence[FoundVideo]) -> list[FoundVideo]:
    """The followed streamers' videos to scan, newest first: the user asked for every one of them.
    The caller passes the new ones and those whose scan never finished."""
    wanted = [v for v in videos if v.from_followed and v.status is not FoundStatus.DISMISSED]
    return sorted(wanted, key=lambda v: v.published_at, reverse=True)


def scanned_since(videos: Sequence[FoundVideo], since: datetime) -> int:
    """How many videos were scanned since ``since`` (the autopilot's daily budget)."""
    return sum(1 for v in videos if v.scanned_at is not None and v.scanned_at >= since)
