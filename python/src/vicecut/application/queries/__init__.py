"""Read side (CQRS-lite): DTOs shaped for the UI and the protocol the
storage adapter implements with plain SQL (no aggregates on the read path)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ClipListItem:
    id: str
    hook: str
    channel_name: str
    status: str
    viral_score: int
    duration_s: float
    layout: str
    created_at: datetime | None
    has_media: bool


@dataclass(frozen=True, slots=True)
class ClipDetail:
    item: ClipListItem
    caption: str
    hashtags: tuple[str, ...]
    category: str
    reason: str
    video_id: str
    chat_score: float | None
    window_start_s: float | None
    window_end_s: float | None


@dataclass(frozen=True, slots=True)
class ChannelListItem:
    id: str
    channel_id: str
    handle: str
    name: str
    status: str
    priority: int
    auto_discovered: bool
    added_at: datetime
    note: str
    clips_7d: int
    avg_score: float | None


@dataclass(frozen=True, slots=True)
class PublicationItem:
    id: str
    clip_id: str
    account: str
    status: str
    caption: str
    created_at: datetime
    published_at: datetime | None
    remote_ref: str | None
    error: str | None


@dataclass(frozen=True, slots=True)
class DashboardSummary:
    moments_24h: int
    clips_total: int
    pending_review: int
    scheduled: int
    published: int
    failed_publications: int
    rejected: int


@dataclass(frozen=True, slots=True)
class SourceQuality:
    """How one moment source has fared: regions it pointed at, how many the AI let through (the
    score threshold; regions only cut by the best-N rule count as through), how many clips you
    approved or rejected. Data to tune the source weights by hand."""

    source: str
    proposed: int
    passed_ai: int
    approved: int
    rejected: int


@dataclass(frozen=True, slots=True)
class ClipFilter:
    statuses: tuple[str, ...] = ()
    limit: int = 50
    before: str = ""  # cursor: list clips created before this clip id


class StudioQueries(Protocol):
    def dashboard(self, since: datetime) -> DashboardSummary: ...

    def moment_source_quality(self) -> Sequence[SourceQuality]: ...

    def clips(self, query: ClipFilter) -> Sequence[ClipListItem]: ...

    def clip(self, clip_id: str) -> ClipDetail:
        """Raises ``NotFoundError``."""
        ...

    def clip_media_path(self, clip_id: str) -> str:
        """Raises ``NotFoundError`` when the clip or its video file is missing."""
        ...

    def publications(self, statuses: tuple[str, ...], limit: int) -> Sequence[PublicationItem]: ...

    def channels(self, statuses: tuple[str, ...], since: datetime) -> Sequence[ChannelListItem]:
        """Blocked last, then by priority; clip stats counted from ``since``."""
        ...
