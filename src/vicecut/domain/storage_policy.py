"""Disk retention rules (Specification-style, pure): which clips and live recordings to delete.

Clip statuses are the string values of the clip state machine. Only
finished clips (published / rejected) are ever deleted; anything still on its way to TikTok is
protected, and unknown statuses are kept (fail safe).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from vicecut.domain.errors import DomainError

DELETABLE_STATUSES = frozenset({"published", "rejected", "rejected_auto"})
PROTECTED_STATUSES = frozenset({"pending_review", "approved", "scheduled", "publishing"})


@dataclass(frozen=True, slots=True)
class StoredClip:
    """What the cleanup needs to know about one clip on disk."""

    clip_id: str
    status: str
    size_bytes: int
    finished_at: datetime

    def __post_init__(self) -> None:
        if not self.clip_id:
            raise DomainError("clip_id is required")
        if self.size_bytes < 0:
            raise DomainError("size_bytes must be >= 0")


@dataclass(frozen=True, slots=True)
class StoragePolicy:
    """Keep finished clips ``keep_days`` days and the total clip size within ``quota_bytes``."""

    keep_days: int = 30
    quota_bytes: int = 50 * 1024**3

    def __post_init__(self) -> None:
        if self.keep_days < 0 or self.quota_bytes < 0:
            raise DomainError("keep_days and quota_bytes must be >= 0")

    def is_deletable(self, clip: StoredClip) -> bool:
        """Specification: only finished clips may ever be deleted."""
        return clip.status in DELETABLE_STATUSES and clip.status not in PROTECTED_STATUSES

    def clips_to_delete(self, clips: Sequence[StoredClip], now: datetime) -> list[StoredClip]:
        """Deletable clips, oldest first: every expired one, then more while over quota."""
        cutoff = now - timedelta(days=self.keep_days)
        remaining = _total_size(clips)
        chosen: list[StoredClip] = []
        for clip in sorted(filter(self.is_deletable, clips), key=_age_key):
            if clip.finished_at > cutoff and remaining <= self.quota_bytes:
                break
            chosen.append(clip)
            remaining -= clip.size_bytes
        return chosen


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


def _total_size(clips: Iterable[StoredClip]) -> int:
    return sum(c.size_bytes for c in clips)
