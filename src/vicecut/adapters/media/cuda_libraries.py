"""The CUDA libraries the GPU speech model (CTranslate2) loads by name on Windows.

NVIDIA's pip wheels (the ``vicecut[gpu]`` extra) put cuBLAS and cuDNN in
``site-packages/nvidia/<library>/bin``, a folder Windows does not search; ``scripts/env.ps1`` used
to add those folders to the PATH by hand, and starting ViceCut without it broke transcription.
"""

from __future__ import annotations

import ctypes
import importlib.util
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

REQUIRED = ("cublas64_12.dll", "cudnn64_9.dll")  # CTranslate2 4.x: CUDA 12, cuDNN 9


def wheel_roots() -> list[Path]:
    """The ``nvidia`` namespace package's folders (none without the GPU extra)."""
    spec = importlib.util.find_spec("nvidia")
    if spec is None or spec.submodule_search_locations is None:
        return []
    return [Path(location) for location in spec.submodule_search_locations]


def wheel_folders(roots: Iterable[Path]) -> list[Path]:
    """``<root>/<library>/bin`` folders that hold DLLs, sorted."""
    return sorted(
        folder
        for root in roots
        if root.is_dir()
        for folder in root.glob("*/bin")
        if any(folder.glob("*.dll"))
    )


def _load_by_name(name: str) -> object:
    if sys.platform != "win32":
        raise OSError(f"{name} is a Windows library")
    return ctypes.WinDLL(name, winmode=0)  # winmode=0: the standard search, PATH included


def missing_libraries(load: Callable[[str], object] = _load_by_name) -> list[str]:
    """The required libraries Windows cannot load by name (as CTranslate2 will try)."""
    missing = []
    for name in REQUIRED:
        try:
            load(name)
        except OSError:
            missing.append(name)
    return missing
