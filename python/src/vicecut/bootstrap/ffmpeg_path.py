"""Which ffmpeg ViceCut runs: the one on the PATH, or one in a folder of its own.

A folder of its own matters for the GPU: an ffmpeg build expects a minimum NVIDIA driver for
NVENC and NVDEC (ffmpeg 9 asks for 610+), so a system ffmpeg newer than the driver encodes on the
CPU only.
Setting ``[app] ffmpeg_dir`` (or ``VICECUT_FFMPEG_DIR``) puts that folder first on the PATH of
this process, so ViceCut, yt-dlp and the recorder all use it; the system ffmpeg is left alone.
"""

from __future__ import annotations

import os
from collections.abc import MutableMapping
from pathlib import Path

from vicecut.domain.errors import ConfigError

ENV_NAME = "VICECUT_FFMPEG_DIR"


def use_ffmpeg_dir(configured: str, environ: MutableMapping[str, str] = os.environ) -> Path | None:
    """Puts the chosen folder first on the PATH; ``None`` when none is chosen."""
    chosen = environ.get(ENV_NAME) or configured
    if not chosen:
        return None
    folder = Path(chosen).expanduser()
    if not any((folder / name).is_file() for name in ("ffmpeg.exe", "ffmpeg")):
        raise ConfigError(f"no ffmpeg in {folder} (set by [app] ffmpeg_dir or {ENV_NAME})")
    path = environ.get("PATH", "")
    if not path.startswith(str(folder) + os.pathsep):
        environ["PATH"] = f"{folder}{os.pathsep}{path}"
    return folder
