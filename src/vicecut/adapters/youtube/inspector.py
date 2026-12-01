"""Video metadata without downloading anything: title, length, "Most replayed", chapters."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from vicecut.adapters.youtube.login import translated
from vicecut.adapters.youtube.ytdlp import Extractor, Info, stream_from_info, ytdlp_extract
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.signals import HeatPoint
from vicecut.domain.video import VideoMetadata

_WAS_LIVE = ("was_live", "post_live")


class YtDlpVideoInspector:
    def __init__(self, extract: Extractor = ytdlp_extract) -> None:
        self._extract = extract

    def inspect(self, url: str) -> VideoMetadata:
        try:
            info = self._extract(url, {})
        except ExternalServiceError as exc:
            raise translated(exc) from exc
        return metadata_from_info(info)


def metadata_from_info(info: Info) -> VideoMetadata:
    stream = stream_from_info(info)
    if stream.is_live:
        raise ExternalServiceError("this video is live right now: scan it after it ends")
    if stream.duration_s <= 0:
        raise ExternalServiceError("YouTube did not report the length of this video")
    return VideoMetadata(
        stream=stream,
        heatmap=heat_points(info.get("heatmap")),
        chapters=len(info.get("chapters") or ()),
        was_live=_has_chat_replay(info),
    )


def _has_chat_replay(info: Info) -> bool:
    """A finished live, or a premiere: it reports ``not_live`` but offers its chat replay as the
    ``live_chat`` subtitle track (measured on a GTA VI premiere, 2026-11-27)."""
    subtitles = info.get("subtitles")
    offers_chat = isinstance(subtitles, Mapping) and "live_chat" in subtitles
    return info.get("live_status") in _WAS_LIVE or bool(info.get("was_live")) or offers_chat


def heat_points(raw: object) -> tuple[HeatPoint, ...]:
    """yt-dlp's ``heatmap`` list; anything malformed is ignored (no data is a normal answer)."""
    if not isinstance(raw, Sequence) or isinstance(raw, str):
        return ()
    points: list[HeatPoint] = []
    for item in raw:
        point = _point(item) if isinstance(item, Mapping) else None
        if point is None:
            return ()
        points.append(point)
    return tuple(points)


def _point(item: Mapping[str, Any]) -> HeatPoint | None:
    try:
        start, end, value = (float(item[k]) for k in ("start_time", "end_time", "value"))
    except (KeyError, TypeError, ValueError):
        return None
    return HeatPoint(start, end, min(max(value, 0.0), 1.0)) if end > start >= 0 else None
