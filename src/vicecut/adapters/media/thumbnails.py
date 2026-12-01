"""``ClipThumbnails``: a small still of a rendered clip for the clip grid.

The grid used to load every clip's video to show its first frame (forty MP4 files for one page).
A JPEG about 20 KB, made once next to the clip on first request, is all a card needs.
"""

from __future__ import annotations

from pathlib import Path

from vicecut.adapters.media.ffmpeg import FfmpegRunner

THUMB_SUFFIX = ".thumb.jpg"
THUMB_WIDTH = 360  # the widest a card shows (2x for sharp screens)
STILL_AT_S = 1.0  # after the first second: the hook is on screen and the picture has settled


class ClipThumbnails:
    def __init__(self, ffmpeg: FfmpegRunner) -> None:
        self._ffmpeg = ffmpeg

    def of(self, video: str) -> str:
        """The still of ``video``, made when missing or older than the video. Raises
        ``RenderError``."""
        source = Path(video)
        still = source.with_name(source.stem + THUMB_SUFFIX)
        if still.is_file() and still.stat().st_mtime >= source.stat().st_mtime:
            return str(still)
        scale = f"scale={THUMB_WIDTH}:-2"
        args = ["-ss", str(STILL_AT_S), "-i", str(source), "-frames:v", "1", "-vf", scale]
        self._ffmpeg.run([*args, "-q:v", "4", str(still)])
        return str(still)
