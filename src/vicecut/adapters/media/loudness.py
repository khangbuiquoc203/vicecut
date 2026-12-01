"""Loudness of a video's audio track, one level (dB) per second.

Only the audio-only stream is downloaded (about 0.45 MB per minute), never the video. ffmpeg's
``astats`` filter measures the RMS level of each second.
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.youtube.audio_track import download_audio
from vicecut.application.ports.moments import LoudnessCurve
from vicecut.application.progress import current_progress
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.video import VideoMetadata

log = logging.getLogger(__name__)
_FILTER = (
    "aresample=8000,asetnsamples=n=8000:p=0,astats=metadata=1:reset=1,"
    "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-"
)
_LEVEL = re.compile(r"RMS_level=(-?[\d.]+|-inf)")
SILENCE_DB = -90.0


def parse_levels(output: str) -> tuple[float, ...]:
    """One dB value per line of ``ametadata`` output (silence, ``-inf``, becomes -90 dB)."""
    levels: list[float] = []
    for match in _LEVEL.finditer(output):
        text = match.group(1)
        levels.append(SILENCE_DB if text == "-inf" else max(float(text), SILENCE_DB))
    return tuple(levels)


class YtDlpLoudness:
    def __init__(
        self,
        ffmpeg: FfmpegRunner,
        work_root: Path,
        extra: Callable[[], Mapping[str, Any]] = dict,
    ) -> None:
        self._ffmpeg = ffmpeg
        self._work_root = work_root
        self._extra = extra

    def measure(self, video: VideoMetadata) -> LoudnessCurve:
        self._work_root.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix="audio-", dir=self._work_root))
        try:
            audio = download_audio(video, workdir, self._extra())
            size = audio.stat().st_size
            current_progress().update(None, "Measuring the loudness of the audio track")
            return LoudnessCurve(self._analyse(audio), size)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)  # the audio is not kept

    def _analyse(self, audio: Path) -> tuple[float, ...]:
        args = ["-i", str(audio), "-vn", "-ac", "1", "-af", _FILTER, "-f", "null", "-"]
        try:
            output = self._ffmpeg.capture(args)
        except subprocess.TimeoutExpired as exc:
            raise ExternalServiceError("measuring the audio took too long") from exc
        levels = parse_levels(output)
        if not levels:
            raise ExternalServiceError("no audio level could be measured")
        return levels
