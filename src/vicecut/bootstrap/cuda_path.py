"""Puts the CUDA library folders of NVIDIA's pip wheels on this process's PATH (Windows only), so
the GPU speech model works however ViceCut is started. Elsewhere the libraries are found through the
loader's own settings, which a running process cannot change."""

from __future__ import annotations

import os
import sys
from collections.abc import MutableMapping, Sequence
from pathlib import Path

from vicecut.adapters.media.cuda_libraries import wheel_folders, wheel_roots


def use_cuda_libraries(
    environ: MutableMapping[str, str] | None = None,
    folders: Sequence[Path] | None = None,
    platform: str = sys.platform,
) -> list[Path]:
    """Prepends the folders not on the PATH yet; returns the folders (empty off Windows)."""
    if platform != "win32":
        return []
    env = os.environ if environ is None else environ
    chosen = list(wheel_folders(wheel_roots()) if folders is None else folders)
    entries = env.get("PATH", "").split(";")
    new = [str(folder) for folder in chosen if str(folder) not in entries]
    if new:
        env["PATH"] = ";".join([*new, *[e for e in entries if e]])
    return chosen
