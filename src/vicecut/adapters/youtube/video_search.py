"""yt-dlp search for this week's videos and their details (ADR 0008).

The search is a flat playlist extraction (one request per query); the details of a video are one
metadata request. Errors are translated at this boundary (sign-in walls get the cookies hint).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote_plus

from vicecut.adapters.youtube.login import translated
from vicecut.adapters.youtube.ytdlp import Extractor, ytdlp_extract
from vicecut.application.ports.videos import VideoDetails
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.found_videos import VideoHit
from vicecut.domain.models import Channel

# YouTube search filter: sorted by upload date, uploaded this week, videos only (encoded twice,
# as the search URL expects it).
THIS_WEEK_NEWEST = "CAISBAgDEAE%253D"
CHANNEL_TABS = ("streams", "videos")  # finished live streams first: they have a chat replay


class YtDlpVideoSearch:
    def __init__(self, extract: Extractor = ytdlp_extract) -> None:
        self._extract = extract

    def search(self, query: str, limit: int) -> Sequence[VideoHit]:
        url = (
            f"https://www.youtube.com/results?search_query={quote_plus(query)}"
            f"&sp={THIS_WEEK_NEWEST}"
        )
        info = self._extract(url, {"extract_flat": "in_playlist", "playlistend": limit})
        entries = info.get("entries") or []
        return [hit for hit in (_hit(e) for e in entries if isinstance(e, Mapping)) if hit]

    def channel_videos(self, channel: Channel, limit: int) -> Sequence[VideoHit]:
        """The newest finished live streams, then the newest uploads (two flat requests)."""
        hits: list[VideoHit] = []
        for tab in CHANNEL_TABS:
            info = self._extract(
                f"{channel_url(channel)}/{tab}",
                {"extract_flat": "in_playlist", "playlistend": limit},
            )
            entries = info.get("entries") or []
            found = (_hit(e, channel) for e in entries if isinstance(e, Mapping))
            hits += [hit for hit in found if hit]
        return hits

    def details(self, video_id: str) -> VideoDetails:
        try:
            info = self._extract(f"https://www.youtube.com/watch?v={video_id}", {})
        except ExternalServiceError as exc:
            raise translated(exc) from exc
        status = str(info.get("live_status") or "")
        return VideoDetails(
            title=str(info.get("title") or ""),
            duration_s=float(info.get("duration") or 0.0),
            views=int(info.get("view_count") or 0),
            published_at=published(info),
            was_live=status == "was_live",
            live_now=status in ("is_live", "is_upcoming"),
        )


def channel_url(channel: Channel) -> str:
    if channel.channel_id.startswith("UC"):
        return f"https://www.youtube.com/channel/{channel.channel_id}"
    handle = channel.handle if channel.handle.startswith("@") else f"@{channel.handle}"
    return f"https://www.youtube.com/{handle}"


def _hit(entry: Mapping[str, Any], channel: Channel | None = None) -> VideoHit | None:
    """A search entry names its channel; a channel tab's entries do not (``channel`` is known)."""
    video_id = str(entry.get("id") or "")
    if not video_id:
        return None
    channel = channel or Channel(
        str(entry.get("channel_id") or ""),
        str(entry.get("uploader_id") or ""),
        str(entry.get("channel") or entry.get("uploader") or "unknown"),
        auto_discovered=True,
    )
    return VideoHit(
        video_id,
        str(entry.get("title") or ""),
        channel,
        float(entry.get("duration") or 0.0),
        int(entry.get("view_count") or 0),
    )


def published(info: Mapping[str, Any]) -> datetime:
    """When the video went up (a stream: when it started). Raises when YouTube does not say."""
    for key in ("release_timestamp", "timestamp"):
        value = info.get(key)
        if isinstance(value, int | float) and value > 0:
            return datetime.fromtimestamp(value, tz=UTC)
    day = str(info.get("upload_date") or "")
    if len(day) == 8 and day.isdigit():
        return datetime.strptime(day, "%Y%m%d").replace(tzinfo=UTC)
    raise ExternalServiceError(f"no upload date for {info.get('id')}")
