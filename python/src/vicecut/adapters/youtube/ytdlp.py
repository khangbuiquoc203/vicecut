"""yt-dlp backed adapters: live checks, discovery, VOD metadata and VOD footage.

yt-dlp is imported lazily so the rest of the system (and the test-suite) works without it.
All yt-dlp errors are translated to ``ExternalServiceError`` at this boundary.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from vicecut.adapters.deps import require
from vicecut.adapters.youtube.challenge import ChallengeWatch
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.language import looks_vietnamese
from vicecut.domain.models import Channel, LiveStream
from vicecut.domain.topics import mentions_gta6

log = logging.getLogger(__name__)
Info = Mapping[str, Any]
Extractor = Callable[[str, Mapping[str, Any]], Info]

_NOT_LIVE_MARKERS = ("not currently live", "will begin", "premieres in", "is offline")
LIVE_SEARCH_FILTER = "EgJAAQ%253D%253D"  # YouTube search filter: "Live"


def ytdlp_extract(url: str, options: Mapping[str, Any]) -> Info:
    """Run yt-dlp metadata extraction (no download)."""
    yt_dlp = require("yt_dlp", "yt-dlp")
    watch = ChallengeWatch()
    base = {"quiet": True, "skip_download": True, "noprogress": True, "logger": watch}
    try:
        with yt_dlp.YoutubeDL({**base, **options}) as ydl:
            info = ydl.extract_info(url, download=False) or {}
    except yt_dlp.utils.DownloadError as exc:
        raise ExternalServiceError(str(exc)) from exc
    watch.report()
    return info


def stream_from_info(info: Info, channel: Channel | None = None, auto: bool = False) -> LiveStream:
    """Map yt-dlp metadata to a ``LiveStream``; ``channel`` overrides the parsed channel."""
    parsed = Channel(
        channel_id=str(info.get("channel_id") or ""),
        handle=str(info.get("uploader_id") or ""),
        name=str(info.get("channel") or info.get("uploader") or "unknown"),
        auto_discovered=auto,
    )
    is_live = info.get("live_status") == "is_live" or bool(info.get("is_live"))
    return LiveStream(
        video_id=str(info["id"]),
        channel=channel or parsed,
        title=str(info.get("title") or ""),
        is_live=is_live,
        concurrent_viewers=int(info.get("concurrent_view_count") or 0),
        duration_s=float(info.get("duration") or 0.0),
    )


class YtDlpLiveFinder:
    """Checks ``/channel/<id>/live`` (or ``/@handle/live``) for an ongoing broadcast."""

    def __init__(self, extract: Extractor = ytdlp_extract) -> None:
        self._extract = extract

    def find_live(self, channel: Channel) -> LiveStream | None:
        try:
            info = self._extract(_live_url(channel), {})
        except ExternalServiceError as exc:
            if any(marker in str(exc).lower() for marker in _NOT_LIVE_MARKERS):
                return None
            raise
        stream = stream_from_info(info, channel=channel)
        return stream if stream.is_live else None


@dataclass(frozen=True, slots=True)
class DiscoverySettings:
    queries: tuple[str, ...]
    min_viewers: int = 300
    max_results_per_query: int = 15
    require_vietnamese: bool = True


class YtDlpLiveDiscovery:
    """Searches YouTube Live and keeps big-enough Vietnamese GTA 6 streams."""

    def __init__(self, settings: DiscoverySettings, extract: Extractor = ytdlp_extract) -> None:
        self._settings = settings
        self._extract = extract

    def discover(self) -> Sequence[LiveStream]:
        seen: set[str] = set()
        found: list[LiveStream] = []
        for query in self._settings.queries:
            for video_id in self._search(query):
                if video_id in seen:
                    continue
                seen.add(video_id)
                stream = self._inspect(video_id)
                if stream is not None and self._accept(stream):
                    found.append(stream)
        return found

    def _search(self, query: str) -> list[str]:
        url = f"https://www.youtube.com/results?search_query={quote_plus(query)}&sp={LIVE_SEARCH_FILTER}"
        options = {
            "extract_flat": "in_playlist",
            "playlistend": self._settings.max_results_per_query,
        }
        entries = self._extract(url, options).get("entries") or []
        return [str(e["id"]) for e in entries if e.get("id")]

    def _inspect(self, video_id: str) -> LiveStream | None:
        try:
            info = self._extract(f"https://www.youtube.com/watch?v={video_id}", {})
        except ExternalServiceError:
            return None
        stream = stream_from_info(info, auto=True)
        return stream if stream.is_live else None

    def _accept(self, stream: LiveStream) -> bool:
        if stream.concurrent_viewers < self._settings.min_viewers:
            return False
        text = f"{stream.title} {stream.channel.name}"
        if not mentions_gta6(text):
            return False
        return not self._settings.require_vietnamese or looks_vietnamese(text)


class YtDlpVideoResolver:
    def __init__(self, extract: Extractor = ytdlp_extract) -> None:
        self._extract = extract

    def resolve(self, url: str) -> LiveStream:
        return stream_from_info(self._extract(url, {}))


MAX_RECORD_HEIGHT = 1080
_NO_CODEC = {"", "none"}


def hls_urls(stream: LiveStream, extract: Extractor = ytdlp_extract) -> tuple[str, ...]:
    """What ffmpeg should record: one muxed HLS URL, or a video URL followed by an audio URL.

    yt-dlp's selector syntax fails with "Requested format is not available" when no single format
    matches, and YouTube often serves live streams as separate video-only and audio-only HLS
    playlists. So we ask for metadata only and choose among the formats ourselves.
    """
    info = extract(stream.url, {"format": "best", "ignore_no_formats_error": True})
    formats = [f for f in info.get("formats") or [] if f.get("url")]
    muxed = [f for f in formats if _has_video(f) and _has_audio(f)]
    if muxed:
        return (str(max(muxed, key=_preference)["url"]),)
    video = [f for f in formats if _has_video(f)]
    audio = [f for f in formats if _has_audio(f) and not _has_video(f)]
    if video and audio:
        return (str(max(video, key=_preference)["url"]), str(max(audio, key=_audio_rank)["url"]))
    if info.get("url"):
        return (str(info["url"]),)
    seen = ", ".join(str(f.get("format_id")) for f in info.get("formats") or []) or "none"
    raise ExternalServiceError(f"no recordable stream for {stream.video_id} (formats: {seen})")


def _has_video(fmt: Mapping[str, Any]) -> bool:
    return fmt.get("vcodec") not in _NO_CODEC


def _has_audio(fmt: Mapping[str, Any]) -> bool:
    acodec = fmt.get("acodec")
    if acodec is None:  # yt-dlp leaves it unset for audio-only HLS entries (their vcodec is "none")
        return fmt.get("vcodec") == "none"
    return acodec not in _NO_CODEC


def _preference(fmt: Mapping[str, Any]) -> tuple[bool, int, bool]:
    """Higher is better: fits the height cap, then taller (below the cap) or the smallest above
    it, then HLS (ffmpeg follows live playlists natively)."""
    height = int(fmt.get("height") or 0)
    fits = height <= MAX_RECORD_HEIGHT
    is_hls = "m3u8" in str(fmt.get("protocol"))
    return fits, height if fits else -height, is_hls


def _audio_rank(fmt: Mapping[str, Any]) -> tuple[bool, float]:
    return "m3u8" in str(fmt.get("protocol")), float(fmt.get("abr") or 0)


def _live_url(channel: Channel) -> str:
    if channel.channel_id.startswith("UC"):
        return f"https://www.youtube.com/channel/{channel.channel_id}/live"
    handle = channel.handle if channel.handle.startswith("@") else f"@{channel.handle}"
    return f"https://www.youtube.com/{handle}/live"


def _single_output(directory: Path, prefix: str) -> Path:
    matches = sorted(p for p in directory.iterdir() if p.name.startswith(prefix))
    if not matches:
        raise ExternalServiceError(f"expected output {prefix}* in {directory}")
    return matches[0]
