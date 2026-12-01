"""Tiny synthetic videos for the demo clips, so cards and the player show something."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)
_SIZE = "270x480"  # 9:16, small: these are placeholders, not renders
_SECONDS = 3
_TIMEOUT_S = 30


def make_demo_clip(path: Path, index: int) -> bool:
    """Write a short 9:16 test-pattern video; False when ffmpeg is missing or fails."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc2=size={_SIZE}:rate=24:duration={_SECONDS}",
        "-f", "lavfi", "-i", f"sine=frequency={220 + 60 * index}:duration={_SECONDS}",
        "-vf", f"hue=h={40 * index}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path),
    ]  # fmt: skip
    try:
        subprocess.run(command, capture_output=True, timeout=_TIMEOUT_S, check=True)
    except (OSError, subprocess.SubprocessError):
        log.warning("could not create the demo video %s", path.name)
        return False
    return True
