"""Follow an ffmpeg ``-progress <file>`` file while another program (yt-dlp) runs ffmpeg.

yt-dlp hands a section download to ffmpeg and reports nothing while it runs, so its own
``progress_hooks`` stay silent. ffmpeg can write the same ``key=value`` blocks it prints for
``-progress pipe:1`` into a file instead; this thread reads the new lines as they appear and turns
them into progress: seconds downloaded against the length of the section, bytes written, speed.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from types import TracebackType

from vicecut.adapters.media.ffmpeg_progress import FfmpegProgressParser
from vicecut.application.progress import ProgressSink, metric_values
from vicecut.domain.errors import ViceCutError
from vicecut.domain.progress import (
    BYTES_DONE,
    BYTES_PER_S,
    SECONDS_DONE,
    SECONDS_TOTAL,
)

POLL_S = 0.5
_SPEED_WINDOW_S = 4.0  # bytes per second is measured over about this long


class ProgressFileTail:
    """``with ProgressFileTail(path, expected_s, sink, label): run_the_download()``.

    A cancel raised by the sink ends the following (the download itself ends when ffmpeg does)."""

    def __init__(self, path: Path, expected_s: float, sink: ProgressSink, label: str) -> None:
        self._path = path
        self._expected_s = expected_s
        self._sink = sink
        self._label = label
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="progress-tail", daemon=True)
        self._offset = 0
        self._parser = FfmpegProgressParser()
        self._speed = _ByteSpeed()
        self.cancelled = False

    def __enter__(self) -> ProgressFileTail:
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.is_set():
            if not self._read_new_lines():
                return
            self._stop.wait(POLL_S)
        self._read_new_lines()  # what ffmpeg wrote just before it ended

    def _read_new_lines(self) -> bool:
        """False once the sink refused an update (the job was cancelled): stop following."""
        try:
            with self._path.open("rb") as handle:
                handle.seek(self._offset)
                data = handle.read()
        except OSError:
            return True  # ffmpeg has not created the file yet
        complete = data[: data.rfind(b"\n") + 1]
        self._offset += len(complete)
        for line in complete.decode("utf-8", "replace").splitlines():
            sample = self._parser.feed(line)
            if sample is not None and not self._report(sample.out_time_s, sample.total_size):
                return False
        return True

    def _report(self, seconds: float, size: int | None) -> bool:
        per_second = None if size is None else self._speed.observe(time.monotonic(), size)
        metrics = metric_values(
            **{
                SECONDS_DONE: seconds,
                SECONDS_TOTAL: self._expected_s,
                BYTES_DONE: None if size is None else float(size),
                BYTES_PER_S: per_second,
            }
        )
        fraction = min(seconds / self._expected_s, 1.0) if self._expected_s > 0 else None
        try:
            self._sink.update(fraction, f"Downloading {self._label}", metrics)
        except ViceCutError:  # cancelled from inside the sink
            self.cancelled = True
            return False
        return True


class _ByteSpeed:
    """Bytes per second over roughly the last few seconds."""

    def __init__(self) -> None:
        self._points: list[tuple[float, int]] = []

    def observe(self, now: float, size: int) -> float | None:
        self._points.append((now, size))
        while len(self._points) > 2 and now - self._points[1][0] >= _SPEED_WINDOW_S:
            self._points.pop(0)
        first_t, first_size = self._points[0]
        if now - first_t <= 0:
            return None
        return max(size - first_size, 0) / (now - first_t)
