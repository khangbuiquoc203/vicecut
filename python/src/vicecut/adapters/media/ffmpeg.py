"""Thin, safe wrapper around the ffmpeg/ffprobe binaries.

Rules: argument lists only (never a shell), absolute binary paths, timeouts on every call.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vicecut.adapters.media.ffmpeg_progress import FfmpegProgressParser
from vicecut.adapters.media.process import (
    ManagedProcess,
    kill_tree,
    run_capturing,
    spawn_managed,
)
from vicecut.application.progress import ProgressSink, current_progress, metric_values
from vicecut.domain.errors import ConfigError, RenderError
from vicecut.domain.progress import SECONDS_DONE, SECONDS_TOTAL, SPEED_X

_BASE_ARGS = ("-hide_banner", "-loglevel", "error", "-nostdin", "-y")


@dataclass(frozen=True, slots=True)
class MediaInfo:
    width: int
    height: int
    duration_s: float
    has_audio: bool


def resolve_binary(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise ConfigError(f"'{name}' not found on PATH; install ffmpeg")
    return path


class FfmpegRunner:
    def __init__(
        self, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe", timeout_s: float = 900
    ) -> None:
        self._names = (ffmpeg, ffprobe)
        self._found: tuple[str, str] | None = None
        self._timeout_s = timeout_s

    @property
    def _ffmpeg(self) -> str:
        return self._binaries()[0]

    @property
    def _ffprobe(self) -> str:
        return self._binaries()[1]

    def _binaries(self) -> tuple[str, str]:
        """Looked up on first use, so Studio starts on a machine without ffmpeg (System health then
        says how to install it). Raises ``ConfigError`` when a program is missing."""
        if self._found is None:
            self._found = (resolve_binary(self._names[0]), resolve_binary(self._names[1]))
        return self._found

    def run(
        self, args: Sequence[str], cwd: Path | None = None, expected_s: float | None = None
    ) -> None:
        """Run ffmpeg to completion; raise ``RenderError`` with the stderr tail on failure.
        With ``expected_s`` (the output's length) progress goes to the ambient ``ProgressSink``."""
        if expected_s is not None and expected_s > 0:
            self._run_reporting([self._ffmpeg, *_BASE_ARGS, *args], cwd, expected_s)
            return
        command = [self._ffmpeg, *_BASE_ARGS, *args]
        try:
            result = run_capturing(command, self._timeout_s, cwd)
        except subprocess.TimeoutExpired as exc:
            raise RenderError(f"ffmpeg timed out after {self._timeout_s}s") from exc
        if result.returncode != 0:
            raise RenderError(f"ffmpeg failed ({result.returncode}): {result.stderr[-800:]}")

    def capture(self, args: Sequence[str], timeout_s: float = 1800) -> str:
        """Run ffmpeg and return its standard output (for filters that print measurements)."""
        base = ["-hide_banner", "-nostats", "-loglevel", "error", "-nostdin"]
        result = run_capturing([self._ffmpeg, *base, *args], timeout_s)
        if result.returncode != 0:
            raise RenderError(f"ffmpeg failed ({result.returncode}): {result.stderr[-400:]}")
        return result.stdout

    def _run_reporting(self, command: list[str], cwd: Path | None, expected_s: float) -> None:
        sink = current_progress()
        full = [command[0], "-progress", "pipe:1", "-nostats", *command[1:]]
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(
                full, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors,
                text=True,
            )  # fmt: skip
            timer = threading.Timer(self._timeout_s, process.kill)
            timer.start()
            try:
                self._follow(process, expected_s, sink)
                code = process.wait()
            finally:
                timer.cancel()
                if process.poll() is None:  # cancelled or failed while reading: stop ffmpeg
                    kill_tree(process)
                    process.wait()
            if code != 0:
                errors.seek(0)
                tail = errors.read().decode("utf-8", "replace")[-800:]
                raise RenderError(f"ffmpeg failed ({code}): {tail}")

    @staticmethod
    def _follow(process: subprocess.Popen[str], expected_s: float, sink: ProgressSink) -> None:
        parser = FfmpegProgressParser()
        for line in process.stdout or ():
            sample = parser.feed(line)
            if sample is None:
                continue
            metrics = metric_values(
                **{
                    SECONDS_DONE: sample.out_time_s,
                    SECONDS_TOTAL: expected_s,
                    SPEED_X: sample.speed_x,
                }
            )
            sink.update(min(sample.out_time_s / expected_s, 1.0), None, metrics)

    def spawn(self, args: Sequence[str], log_file: Path) -> ManagedProcess:
        """Start a long-running ffmpeg (e.g. a live recorder); stderr goes to ``log_file``.
        Stopping it ends the whole process tree (see ``process.py``)."""
        return spawn_managed([self._ffmpeg, *_BASE_ARGS, *args], log_file)

    def probe(self, path: Path) -> MediaInfo:
        command = [
            self._ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_streams",
            "-show_format",
            str(path),
        ]
        try:
            result = run_capturing(command, 60)
        except subprocess.TimeoutExpired as exc:
            raise RenderError(f"ffprobe timed out on {path}") from exc
        if result.returncode != 0:
            raise RenderError(f"ffprobe failed on {path}: {result.stderr[-400:]}")
        return _parse_probe(json.loads(result.stdout or "{}"))


def _parse_probe(data: dict[str, Any]) -> MediaInfo:
    streams: list[dict[str, Any]] = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise RenderError("no video stream found")
    fmt: dict[str, Any] = data.get("format") or {}
    duration = float(fmt.get("duration") or video.get("duration") or 0.0)
    return MediaInfo(
        width=int(video.get("width", 0)),
        height=int(video.get("height", 0)),
        duration_s=duration,
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
    )
