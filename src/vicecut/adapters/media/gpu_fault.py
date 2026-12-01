"""The GPU speech model failing for good: a CUDA library that cannot be loaded.

Measured (2026-11-27, CTranslate2 4.9 on Windows): when cuBLAS is missing the first transcription
fails in 0.3 s, and every later one in the same process, even with a freshly loaded model, hangs
forever inside CTranslate2. So after that error no Whisper model is called again in this process,
and the error stops the job (a ``ConfigError``) instead of failing one clip after another.
"""

from __future__ import annotations

import re
import threading

from vicecut.domain.errors import ConfigError

_MISSING_LIBRARY = re.compile(r"Library (\S+) is not found or cannot be loaded")


class GpuLibraryError(ConfigError):
    """The GPU speech model cannot run in this process."""


class GpuFault:
    """Shared by every Whisper model of the process, and kept when they are rebuilt."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._message: str | None = None

    def check(self) -> None:
        """Raises the remembered failure, if there is one."""
        with self._lock:
            message = self._message
        if message is not None:
            raise GpuLibraryError(message)

    def raise_if_fatal(self, exc: Exception) -> None:
        """Remembers and raises a missing CUDA library; returns for any other failure."""
        found = _MISSING_LIBRARY.search(str(exc))
        if found is None:
            return
        message = (
            f"The speech model cannot use the GPU: {found.group(1)} is not found. Install the GPU "
            'libraries (pip install "vicecut[gpu]") or set the speech device to CPU in Settings, '
            "then restart ViceCut. The model is not tried again before a restart: after this error "
            "it hangs."
        )
        with self._lock:
            self._message = message
        raise GpuLibraryError(message) from exc
