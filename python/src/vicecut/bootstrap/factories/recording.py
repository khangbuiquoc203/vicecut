"""The live recorder (ring buffer) and the footage cut from it.

The buffer settings are fixed while the engine runs (apply level ENGINE_RESTART): the recorder is
rebuilt from the current settings on every engine start, and live footage is always cut with the
settings of the recorder that is running.
"""

from __future__ import annotations

from pathlib import Path

from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.system import SystemClock
from vicecut.adapters.youtube.recorder import RecorderSettings, RingBufferFootage, SegmentRecorder
from vicecut.adapters.youtube.ytdlp import Extractor, hls_urls
from vicecut.application.ports import SettingsProvider
from vicecut.domain.models import LiveStream, TimeWindow


class RecordingParts:
    def __init__(
        self,
        provider: SettingsProvider,
        data_dir: Path,
        ffmpeg: FfmpegRunner,
        clock: SystemClock,
        extract: Extractor,
    ) -> None:
        self._extract = extract
        self._provider = provider
        self._dir = data_dir / "recordings"
        self._ffmpeg = ffmpeg
        self._clock = clock
        self._current: tuple[RecorderSettings, SegmentRecorder] | None = None

    @property
    def settings(self) -> RecorderSettings:
        return self._built()[0]

    @property
    def recorder(self) -> SegmentRecorder:
        return self._built()[1]

    def restart(self) -> None:
        self._current = None

    def footage(self) -> _RunningBuffer:
        return _RunningBuffer(self)

    def _media_url(self, stream: LiveStream) -> tuple[str, ...]:
        return hls_urls(stream, self._extract)

    def _built(self) -> tuple[RecorderSettings, SegmentRecorder]:
        if self._current is None:
            live = self._provider.current().live
            settings = RecorderSettings(self._dir, live.segment_s, live.retention_s, live.latency_s)
            self._current = (
                settings,
                SegmentRecorder(settings, self._ffmpeg, self._media_url, self._clock),
            )
        return self._current


class _RunningBuffer:
    """``FootageSource`` cutting with the running recorder's settings."""

    def __init__(self, parts: RecordingParts) -> None:
        self._parts = parts

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path:
        footage = RingBufferFootage(self._parts.settings, self._parts._ffmpeg)
        return footage.fetch(stream, window, workdir)
