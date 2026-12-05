"""Disk retention rules (Specification-style, pure): which clips and live recordings to delete.

The storage limit covers the whole data folder (clips, the footage kept to rewrite hooks, live
recordings, everything). Only the files of finished clips (published / rejected) and footage
left behind by a scan that never made a clip are ever deleted; anything still on its way to
TikTok, or waiting for review, is protected, and unknown statuses are kept (fail safe). When
what is left still does not fit, new scans wait (``StorageFullError``) instead of deleting more.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from vicecut.domain.errors import DomainError

GB = 1024**3
# Footage of a moment that never became a clip (a scan cut short). A scan still running owns
# fresh footage like this, so it is only deletable once a day old.
LEFTOVER = "leftover"
LEFTOVER_GRACE = timedelta(days=1)
DELETABLE_STATUSES = frozenset({"published", "rejected", "rejected_auto", LEFTOVER})
PROTECTED_STATUSES = frozenset({"pending_review", "approved", "scheduled", "publishing"})


class StorageFullError(DomainError):
    """The data folder is over the storage limit and nothing more may be deleted."""


@dataclass(frozen=True, slots=True)
class StoredClip:
    """What the cleanup needs to know about one clip's files (video, still, kept footage)."""

    clip_id: str
    status: str
    size_bytes: int
    finished_at: datetime  # the newest write among its files

    def __post_init__(self) -> None:
        if not self.clip_id:
            raise DomainError("clip_id is required")
        if self.size_bytes < 0:
            raise DomainError("size_bytes must be >= 0")


@dataclass(frozen=True, slots=True)
class StorageUsage:
    """Bytes used in the data folder, per part (``clips``, ``footage``, ``recordings``...)."""

    parts: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if any(size < 0 for size in self.parts.values()):
            raise DomainError("sizes must be >= 0")

    @property
    def total(self) -> int:
        return sum(self.parts.values())


@dataclass(frozen=True, slots=True)
class StoragePolicy:
    """Keep finished clips ``keep_days`` days and the data folder within ``quota_bytes``.
    0 switches either rule off."""

    keep_days: int = 30
    quota_bytes: int = 50 * GB

    def __post_init__(self) -> None:
        if self.keep_days < 0 or self.quota_bytes < 0:
            raise DomainError("keep_days and quota_bytes must be >= 0")

    def over(self, used_bytes: int) -> bool:
        return self.quota_bytes > 0 and used_bytes > self.quota_bytes

    def is_deletable(self, clip: StoredClip, now: datetime) -> bool:
        """Specification: finished clips, and footage a scan left behind over a day ago."""
        if clip.status not in DELETABLE_STATUSES or clip.status in PROTECTED_STATUSES:
            return False
        return clip.status != LEFTOVER or clip.finished_at <= now - LEFTOVER_GRACE

    def clips_to_delete(
        self, clips: Sequence[StoredClip], used_bytes: int, now: datetime
    ) -> list[StoredClip]:
        """Deletable clips, oldest first: every expired one, then more while over the limit."""
        remaining = used_bytes
        chosen: list[StoredClip] = []
        for clip in sorted((c for c in clips if self.is_deletable(c, now)), key=_age_key):
            if not self._expired(clip, now) and not self.over(remaining):
                continue  # kept; a younger one may still be expired (leftover footage)
            chosen.append(clip)
            remaining -= clip.size_bytes
        return chosen

    def _expired(self, clip: StoredClip, now: datetime) -> bool:
        """Leftover footage is never needed again: it goes once past its grace day."""
        if clip.status == LEFTOVER:
            return True  # ``is_deletable`` already waited for the grace day
        return self.keep_days > 0 and clip.finished_at <= now - timedelta(days=self.keep_days)


@dataclass(frozen=True, slots=True)
class StoredRecording:
    """A live recording directory (all runs of one video) and its last write."""

    video_id: str
    last_activity_at: datetime
    size_bytes: int = 0

    def __post_init__(self) -> None:
        if not self.video_id:
            raise DomainError("video_id is required")
        if self.size_bytes < 0:
            raise DomainError("size_bytes must be >= 0")


@dataclass(frozen=True, slots=True)
class RecordingRetention:
    """Delete a live recording once its session ended more than ``grace`` ago."""

    grace: timedelta = timedelta(hours=1)

    def __post_init__(self) -> None:
        if self.grace < timedelta(0):
            raise DomainError("grace must be >= 0")

    def recordings_to_delete(
        self, recordings: Iterable[StoredRecording], active_video_ids: frozenset[str], now: datetime
    ) -> list[StoredRecording]:
        return [
            r
            for r in recordings
            if r.video_id not in active_video_ids and r.last_activity_at <= now - self.grace
        ]


def _age_key(clip: StoredClip) -> tuple[datetime, str]:
    return clip.finished_at, clip.clip_id
