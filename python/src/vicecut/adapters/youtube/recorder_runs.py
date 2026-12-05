"""On-disk layout of live recordings: ``<root>/<video_id>/<run_epoch>/``, one per ffmpeg run.

Each run holds ``meta.json`` (its wall-clock ``started_at``), the ``segments.csv`` written by
ffmpeg and the ``seg_*.ts`` files. When the recorder watchdog restarts ffmpeg (E-01) it opens a
new run; readers stitch all runs of a video back together on real (wall-clock) time.
"""

from __future__ import annotations

import csv
import io
import json
import shutil
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.retry import RetryPolicy
from vicecut.domain.storage_policy import StoredRecording

SEGMENT_LIST = "segments.csv"
META_FILE = "meta.json"


def _default_retry() -> RetryPolicy:
    return RetryPolicy(base_delay_s=5, multiplier=2, max_delay_s=120, max_attempts=6)


@dataclass(frozen=True, slots=True)
class RecorderSettings:
    root: Path
    segment_s: int = 10
    retention_s: int = 900
    latency_s: float = 0.0  # positive if chat timestamps run ahead of the recorded picture
    wait_for_footage_s: float = 60.0
    retry: RetryPolicy = field(default_factory=_default_retry)  # watchdog re-resolve attempts


@dataclass(frozen=True, slots=True)
class Segment:
    name: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class TimedSegment:
    """A segment file placed on the wall clock (epoch seconds)."""

    path: Path
    start: float
    end: float


def parse_segment_list(text: str) -> list[Segment]:
    """Parse ffmpeg's ``-segment_list_type csv`` output (name,start,end per line)."""
    rows = csv.reader(io.StringIO(text))
    return [Segment(r[0], float(r[1]), float(r[2])) for r in rows if len(r) >= 3]


def select_segments(segments: Sequence[Segment], start: float, end: float) -> list[Segment]:
    """Segments overlapping [start, end] on the recording's own (relative) timeline."""
    return [s for s in segments if s.end > start and s.start < end]


@dataclass(frozen=True, slots=True)
class RecordingRun:
    directory: Path
    started_at: float

    def timeline(self) -> list[TimedSegment]:
        offset = self.started_at
        return [
            TimedSegment(self.directory / s.name, offset + s.start, offset + s.end)
            for s in _relative(_read_segments(self.directory))
        ]


def list_runs(video_dir: Path) -> list[RecordingRun]:
    """All runs of one video, oldest first; entries without a readable meta are skipped."""
    if not video_dir.is_dir():
        return []
    runs: list[RecordingRun] = []
    for directory in video_dir.iterdir():
        try:
            runs.append(RecordingRun(directory, read_started_at(directory)))
        except ExternalServiceError:
            continue  # not a run: a stray file, or a run whose meta was never written
    return sorted(runs, key=lambda run: run.started_at)


def stitched_timeline(runs: Sequence[RecordingRun]) -> list[TimedSegment]:
    return sorted((s for run in runs for s in run.timeline()), key=lambda s: s.start)


def new_run_directory(video_dir: Path, started_at: float) -> Path:
    """Create ``<video_dir>/<epoch>/``; bumps the epoch if a run already started that second."""
    epoch = int(started_at)
    while True:
        directory = video_dir / str(epoch)
        try:
            directory.mkdir(parents=True)
        except FileExistsError:
            epoch += 1
            continue
        return directory


def write_meta(directory: Path, started_at: float, video_id: str) -> None:
    """Written atomically so a concurrent reader never sees a half-written file."""
    temporary = directory / f"{META_FILE}.tmp"
    temporary.write_text(
        json.dumps({"started_at": started_at, "video_id": video_id}), encoding="utf-8"
    )
    temporary.replace(directory / META_FILE)


def read_started_at(directory: Path) -> float:
    try:
        return float(json.loads((directory / META_FILE).read_text(encoding="utf-8"))["started_at"])
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ExternalServiceError(f"not a recording run: {directory}") from exc


def prune_runs(runs: Sequence[RecordingRun], retention_s: float) -> None:
    """Delete segments older than the retention period (across runs) and spent older runs.

    The newest run is never removed: its ffmpeg may still be writing into it.
    """
    timelines = [(run, run.timeline()) for run in runs]
    ends = [s.end for _, timeline in timelines for s in timeline]
    if not ends:
        return
    cutoff = max(ends) - retention_s
    for _, timeline in timelines:
        for segment in timeline:
            if segment.end < cutoff:
                segment.path.unlink(missing_ok=True)
    for run, timeline in timelines[:-1]:
        if all(s.end < cutoff for s in timeline):
            shutil.rmtree(run.directory, ignore_errors=True)


def recording_usage(video_dir: Path) -> StoredRecording:
    """Size of all runs of a video and the time of its last write."""
    size, last = 0, video_dir.stat().st_mtime
    for path in video_dir.rglob("*"):
        try:
            stat = path.stat()
        except OSError:
            continue  # pruned while we were scanning
        if path.is_file():
            size += stat.st_size
            last = max(last, stat.st_mtime)
    return StoredRecording(video_dir.name, datetime.fromtimestamp(last, tz=UTC), size)


_RECONNECT = ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]


def recording_args(urls: Sequence[str], run_dir: Path, segment_s: int) -> list[str]:
    """One input: a muxed stream. Two inputs: video-only then audio-only (YouTube often serves
    live streams that way)."""
    inputs = [arg for url in urls for arg in (*_RECONNECT, "-i", url)]
    maps = ["-map", "0:v:0", "-map", "1:a:0" if len(urls) > 1 else "0:a:0?"]
    return [
        *inputs,
        *maps,
        "-c",
        "copy",
        "-f",
        "segment",
        "-segment_time",
        str(segment_s),
        "-segment_list",
        str(run_dir / SEGMENT_LIST),
        "-segment_list_type",
        "csv",
        "-reset_timestamps",
        "1",
        str(run_dir / "seg_%06d.ts"),
    ]


def _read_segments(directory: Path) -> list[Segment]:
    path = directory / SEGMENT_LIST
    if not path.exists():
        return []
    return parse_segment_list(path.read_text(encoding="utf-8"))


def _relative(segments: list[Segment]) -> list[Segment]:
    """Shift times so the first recorded segment starts at 0 (HLS timestamps rarely do)."""
    if not segments:
        return []
    origin = segments[0].start
    return [Segment(s.name, s.start - origin, s.end - origin) for s in segments]
