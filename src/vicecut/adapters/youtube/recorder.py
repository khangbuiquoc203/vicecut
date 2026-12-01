"""Live recording as a rolling buffer of short ffmpeg segments, with a watchdog (E-01).

Chat reacts *after* a moment, so we must already have the footage when a spike fires. The
recorder copies the live HLS stream into 10-second ``.ts`` segments under
``<root>/<video_id>/<run_epoch>/`` (see ``recorder_runs``). If ffmpeg dies (crash, expired HLS
URL) the watchdog resolves the URL again and records into a new run, retrying with backoff.
"""

from __future__ import annotations

import logging
import random
import shutil
import subprocess
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from vicecut.adapters.youtube.recorder_footage import RingBufferFootage
from vicecut.adapters.youtube.recorder_runs import (
    META_FILE,
    SEGMENT_LIST,
    RecorderSettings,
    Segment,
    list_runs,
    new_run_directory,
    parse_segment_list,
    prune_runs,
    recording_args,
    recording_usage,
    select_segments,
    write_meta,
)
from vicecut.application.ports import Clock
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import LiveStream
from vicecut.domain.retry import BackoffState
from vicecut.domain.storage_policy import StoredRecording

__all__ = [
    "META_FILE",
    "SEGMENT_LIST",
    "RecorderSettings",
    "RecordingProcess",
    "RingBufferFootage",
    "Segment",
    "SegmentRecorder",
    "parse_segment_list",
    "select_segments",
]

log = logging.getLogger(__name__)
STOP_TIMEOUT_S = 15


class RecordingProcess(Protocol):
    """The subset of ``subprocess.Popen`` the recorder uses."""

    def poll(self) -> int | None: ...

    def terminate(self) -> None: ...

    def kill(self) -> None: ...

    def wait(self, timeout: float | None = None) -> int: ...


class RecorderRunner(Protocol):
    def spawn(self, args: Sequence[str], log_file: Path) -> RecordingProcess: ...


@dataclass(slots=True)
class _Recording:
    """Mutable per-stream state; ``process`` and ``backoff`` are replaced by the watchdog."""

    stream: LiveStream
    process: RecordingProcess
    backoff: BackoffState = field(default_factory=BackoffState)


class SegmentRecorder:
    """Implements the ``Recorder`` port with one ffmpeg process (per run) per live stream."""

    def __init__(
        self,
        settings: RecorderSettings,
        runner: RecorderRunner,
        media_url: Callable[[LiveStream], str | Sequence[str]],
        clock: Clock,
    ) -> None:
        self._settings = settings
        self._runner = runner
        self._media_url = media_url
        self._clock = clock
        self._recordings: dict[str, _Recording] = {}
        self._lock = threading.Lock()

    def start(self, stream: LiveStream) -> None:
        """Resolve the HLS URL and start the first run; raises ``ExternalServiceError``."""
        urls = _as_urls(self._media_url(stream))
        with self._lock:
            previous = self._recordings.pop(stream.video_id, None)
            process = self._spawn_run(stream, urls)
            self._recordings[stream.video_id] = _Recording(stream, process)
        if previous is not None:
            _terminate(previous.process)

    def stop(self, stream: LiveStream) -> None:
        with self._lock:
            recording = self._recordings.pop(stream.video_id, None)
        if recording is not None:
            _terminate(recording.process)

    def maintain(self, video_id: str) -> None:
        """Per supervisor tick: watchdog, then retention."""
        self.watch(video_id)
        self.prune(video_id)

    def watch(self, video_id: str) -> None:
        """Watchdog (E-01): restart a dead ffmpeg into a new run, backing off on failures."""
        with self._lock:
            recording = self._recordings.get(video_id)
        if recording is None:
            return
        if recording.process.poll() is None:
            recording.backoff = BackoffState()  # healthy: forget earlier failures
            return
        if recording.backoff.exhausted(self._settings.retry):
            self._give_up(recording)
            return
        now = self._clock.now()
        if recording.backoff.ready(now):
            unit = random.random()  # noqa: S311 - backoff jitter, not security
            recording.backoff = recording.backoff.record_failure(self._settings.retry, now, unit)
            self._restart(recording)

    def prune(self, video_id: str) -> None:
        """Delete segments (and spent runs) older than the retention period."""
        prune_runs(list_runs(self._settings.root / video_id), self._settings.retention_s)

    def recordings(self) -> list[StoredRecording]:
        """Recording directories on disk, for the storage cleanup."""
        root = self._settings.root
        if not root.is_dir():
            return []
        return [recording_usage(d) for d in sorted(root.iterdir()) if d.is_dir()]

    def buffer_bytes(self, video_id: str) -> int:
        """Disk the ring buffer of one video uses now (0 when it has no directory yet)."""
        directory = self._settings.root / video_id
        return recording_usage(directory).size_bytes if directory.is_dir() else 0

    def delete_recording(self, video_id: str) -> None:
        directory = self._recording_dir(video_id)
        with self._lock:
            if video_id in self._recordings:
                raise ExternalServiceError(f"recording in progress: {video_id}")
        try:
            shutil.rmtree(directory)
        except OSError as exc:
            raise ExternalServiceError(f"cannot delete recording {video_id}: {exc}") from exc

    def _restart(self, recording: _Recording) -> None:
        stream = recording.stream
        try:
            urls = _as_urls(self._media_url(stream))
        except ExternalServiceError as exc:
            log.warning("recorder %s: re-resolve failed: %s", stream.video_id, exc)
            return
        with self._lock:
            if self._recordings.get(stream.video_id) is not recording:
                return  # stopped while we were resolving
            recording.process = self._spawn_run(stream, urls)
        log.info("recorder %s restarted (attempt %d)", stream.video_id, recording.backoff.failures)

    def _give_up(self, recording: _Recording) -> None:
        video_id = recording.stream.video_id
        with self._lock:
            if self._recordings.get(video_id) is recording:
                del self._recordings[video_id]
        log.error("recorder %s: giving up after %d attempts", video_id, recording.backoff.failures)

    def _spawn_run(self, stream: LiveStream, urls: Sequence[str]) -> RecordingProcess:
        started_at = self._clock.now().timestamp()
        run_dir = new_run_directory(self._settings.root / stream.video_id, started_at)
        write_meta(run_dir, started_at, stream.video_id)
        args = recording_args(urls, run_dir, self._settings.segment_s)
        return self._runner.spawn(args, run_dir / "ffmpeg.log")

    def _recording_dir(self, video_id: str) -> Path:
        root = self._settings.root.resolve()
        directory = (root / video_id).resolve()
        if directory.parent != root or not directory.is_dir():
            raise ExternalServiceError(f"no recording directory for {video_id!r}")
        return directory


def _as_urls(source: str | Sequence[str]) -> Sequence[str]:
    return (source,) if isinstance(source, str) else source


def _terminate(process: RecordingProcess) -> None:
    process.terminate()
    try:
        process.wait(timeout=STOP_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        process.kill()
