"""Ports for finding GTA VI videos on YouTube and keeping the ones found (ADR 0008)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from vicecut.domain.found_videos import FoundStatus, FoundVideo, VideoHit
from vicecut.domain.models import Channel
from vicecut.domain.scanned_videos import ScannedVideo


@dataclass(frozen=True, slots=True)
class VideoDetails:
    """What the video's own page says (one request per video)."""

    title: str
    duration_s: float
    views: int
    published_at: datetime
    was_live: bool  # a finished live stream (it has a chat replay)
    live_now: bool = False  # still live: not a video yet


class VideoSearch(Protocol):
    def search(self, query: str, limit: int) -> Sequence[VideoHit]:
        """Videos of this week for ``query``, newest first. Raises ``ExternalServiceError``."""
        ...

    def channel_videos(self, channel: Channel, limit: int) -> Sequence[VideoHit]:
        """A channel's newest videos and finished live streams. Raises ``ExternalServiceError``."""
        ...

    def details(self, video_id: str) -> VideoDetails:
        """Raises ``ExternalServiceError`` (``LoginRequiredError`` for sign-in walls)."""
        ...


class FoundVideoStore(Protocol):
    def save(self, video: FoundVideo) -> None: ...

    def get(self, video_id: str) -> FoundVideo:
        """Raises ``NotFoundError``."""
        ...

    def list(self, status: FoundStatus) -> Sequence[FoundVideo]:
        """Newest first."""
        ...

    def known(self, video_id: str) -> bool:
        """Found before (whatever its status) or already has moments from a scan."""
        ...

    def unfinished(self, before: datetime) -> Sequence[FoundVideo]:
        """Videos whose scan started before ``before`` and never finished (failed or cut short
        by a restart: not in the scan log)."""
        ...


class ScanLog(Protocol):
    """The past videos scanned to the end: each is scanned once (ADR 0011)."""

    def find(self, video_id: str) -> ScannedVideo | None:
        """The record of an earlier finished scan, or ``None`` when it was never scanned."""
        ...

    def record(self, scan: ScannedVideo) -> None: ...


class JobSubmitter(Protocol):
    def submit(self, kind: str, params: Mapping[str, str]) -> str:
        """Starts a job; returns its id."""
        ...
