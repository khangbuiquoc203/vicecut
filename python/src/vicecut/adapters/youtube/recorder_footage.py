"""``FootageSource`` for live streams: cuts a wall-clock window out of the recorded runs."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

from vicecut.adapters.youtube.recorder_runs import (
    RecorderSettings,
    TimedSegment,
    list_runs,
    stitched_timeline,
)
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import LiveStream, TimeWindow

FOOTAGE_POLL_S = 2.0


class FootageRunner(Protocol):
    def run(self, args: Sequence[str]) -> None: ...


class RingBufferFootage:
    """Maps a moment's wall-clock window onto the segments of every recording run and cuts it.

    Runs are stitched by real time, so footage survives a recorder restart (E-01). A window that
    spans the gap between two runs is cut from the concatenated segments (the gap is skipped).
    """

    def __init__(
        self,
        settings: RecorderSettings,
        runner: FootageRunner,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._runner = runner
        self._sleep = sleep
        self._monotonic = monotonic

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path:
        video_dir = self._settings.root / stream.video_id
        if not list_runs(video_dir):
            raise ExternalServiceError(f"stream was not recorded: {stream.video_id}")
        start = window.start - self._settings.latency_s
        end = window.end - self._settings.latency_s
        timeline = self._wait_for_footage(video_dir, end)
        chosen = [s for s in timeline if s.end > start and s.start < end and s.path.exists()]
        if not chosen:
            raise ExternalServiceError(f"no recorded footage for {stream.video_id} at {window}")
        return self._cut(chosen, max(0.0, start - chosen[0].start), window.duration, workdir)

    def _wait_for_footage(self, video_dir: Path, end: float) -> list[TimedSegment]:
        deadline = self._monotonic() + self._settings.wait_for_footage_s
        while True:
            timeline = stitched_timeline(list_runs(video_dir))
            if timeline and timeline[-1].end >= end:
                return timeline
            if self._monotonic() > deadline:
                return timeline
            self._sleep(FOOTAGE_POLL_S)

    def _cut(
        self, chosen: list[TimedSegment], offset: float, duration: float, workdir: Path
    ) -> Path:
        listing = workdir / "concat.txt"
        listing.write_text(
            "".join(f"file '{s.path.resolve()}'\n" for s in chosen), encoding="utf-8"
        )
        output = workdir / "source.mp4"
        self._runner.run(
            [
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(listing),
                "-ss",
                f"{offset:.3f}",
                "-t",
                f"{duration:.3f}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "18",
                "-c:a",
                "aac",
                str(output),
            ]
        )
        return output
