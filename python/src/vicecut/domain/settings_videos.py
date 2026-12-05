"""Settings of the search for GTA VI videos (ADR 0008) and their fields in the settings table."""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.domain.found_videos import VideoFilter
from vicecut.domain.settings_schema import FieldKind, FieldSpec
from vicecut.domain.topics import DEFAULT_VIDEO_QUERIES


@dataclass(frozen=True, slots=True)
class VideoSearchSettings:
    """Which videos are looked for, how often, and whether ViceCut scans them on its own."""

    enabled: bool = True
    queries: tuple[str, ...] = DEFAULT_VIDEO_QUERIES
    max_results_per_query: int = 20
    max_age_days: int = 7
    min_duration_min: int = 10
    require_vietnamese: bool = True
    interval_min: int = 180
    scan_followed: bool = True  # the followed streamers' new videos are scanned without asking
    auto_scan: bool = False  # off: the user picks the other found videos on the Discover page
    auto_scan_per_day: int = 5  # every automatic scan counts, the followed streamers' first
    clips_per_hour: int = 5  # a scan aims for this many clips per hour of video

    def video_filter(self) -> VideoFilter:
        return VideoFilter(
            float(self.max_age_days), self.min_duration_min * 60.0, self.require_vietnamese
        )


_K = FieldKind
VIDEO_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec("videos.enabled", _K.BOOL),
    FieldSpec("videos.queries", _K.TAGS, content_vi=True, max_length=100, max_items=20),
    FieldSpec("videos.max_results_per_query", _K.INT, minimum=5, maximum=50, step=5, advanced=True),
    FieldSpec("videos.max_age_days", _K.INT, minimum=1, maximum=60, step=1, unit="days"),
    FieldSpec("videos.min_duration_min", _K.INT, minimum=1, maximum=180, step=1, unit="min"),
    FieldSpec("videos.require_vietnamese", _K.BOOL),
    FieldSpec("videos.interval_min", _K.INT, minimum=30, maximum=1440, step=30, unit="min"),
    FieldSpec("videos.scan_followed", _K.BOOL),
    FieldSpec("videos.auto_scan", _K.BOOL),
    FieldSpec("videos.auto_scan_per_day", _K.INT, minimum=1, maximum=20, step=1, unit="videos"),
    FieldSpec("videos.clips_per_hour", _K.INT, minimum=1, maximum=20, step=1, unit="clips"),
)
