"""DTOs of the found GTA VI videos (ADR 0008) and their mapper."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from vicecut.domain.found_videos import FoundVideo


class FoundVideoOut(BaseModel):
    video_id: str
    url: str
    title: str
    channel_name: str
    channel_handle: str
    duration_s: float
    views: int
    published_at: str = Field(description="ISO 8601, UTC")
    was_live: bool = Field(description="A finished live stream (it has a chat replay)")
    views_per_hour: float
    from_followed: bool = Field(description="From a followed streamer's channel")
    status: str = Field(default="new", description="new | dismissed | sign_in_required | scanned")


class ScanFoundIn(BaseModel):
    max_clips: int | None = Field(
        default=None, ge=1, le=40, description="Default: videos.clips_per_hour of its length"
    )


def found_video_out(video: FoundVideo, now: datetime) -> FoundVideoOut:
    return FoundVideoOut(
        video_id=video.video_id,
        url=video.url,
        title=video.title,
        channel_name=video.channel.name,
        channel_handle=video.channel.handle,
        duration_s=video.duration_s,
        views=video.views,
        published_at=video.published_at.isoformat(),
        was_live=video.was_live,
        views_per_hour=round(video.views_per_hour(now), 1),
        from_followed=video.from_followed,
        status=video.status.value,
    )
