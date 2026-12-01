"""Routes footage requests: live streams → ring buffer, past broadcasts → yt-dlp download."""

from __future__ import annotations

from pathlib import Path

from vicecut.application.ports import FootageSource
from vicecut.domain.models import LiveStream, TimeWindow


class FootageRouter:
    def __init__(self, live: FootageSource, vod: FootageSource) -> None:
        self._live = live
        self._vod = vod

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path:
        source = self._live if stream.is_live else self._vod
        return source.fetch(stream, window, workdir)
