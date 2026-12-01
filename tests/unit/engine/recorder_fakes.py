"""Fake ffmpeg runner/process and helpers to lay out recording runs on disk."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from vicecut.adapters.youtube.recorder import META_FILE, SEGMENT_LIST
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import LiveStream


@dataclass
class FakeProcess:
    exit_code: int | None = None
    terminated: bool = False
    killed: bool = False
    hangs: bool = False

    def poll(self) -> int | None:
        return self.exit_code

    def terminate(self) -> None:
        self.terminated = True
        if not self.hangs:
            self.exit_code = -15

    def wait(self, timeout: float | None = None) -> int:
        if self.hangs:
            raise subprocess.TimeoutExpired("ffmpeg", timeout or 0)
        return self.exit_code or 0

    def kill(self) -> None:
        self.killed = True
        self.exit_code = -9


@dataclass
class FakeRunner:
    spawned: list[tuple[list[str], Path]] = field(default_factory=list)
    processes: list[FakeProcess] = field(default_factory=list)
    ran: list[list[str]] = field(default_factory=list)

    def spawn(self, args: Sequence[str], log_file: Path) -> FakeProcess:
        process = FakeProcess()
        self.spawned.append((list(args), log_file))
        self.processes.append(process)
        return process

    def run(self, args: Sequence[str]) -> None:
        self.ran.append(list(args))
        Path(args[-1]).write_bytes(b"clip")


@dataclass
class FakeResolver:
    """``media_url`` callable; raises for the first ``failures`` calls."""

    failures: int = 0
    calls: int = 0
    on_call: Callable[[], None] | None = None

    def __call__(self, stream: LiveStream) -> str:
        self.calls += 1
        if self.on_call is not None:
            self.on_call()
        if self.calls <= self.failures:
            raise ExternalServiceError("HTTP Error 403: HLS expired")
        return f"https://hls.example/{stream.video_id}/{self.calls}.m3u8"


def make_run(video_dir: Path, started_at: float, segments: Sequence[tuple[float, float]]) -> Path:
    """A run directory with meta, a segment list (raw HLS times) and the segment files."""
    run_dir = video_dir / str(int(started_at))
    run_dir.mkdir(parents=True)
    (run_dir / META_FILE).write_text(json.dumps({"started_at": started_at}), encoding="utf-8")
    lines = []
    for i, (start, end) in enumerate(segments):
        name = f"seg_{i:06d}.ts"
        (run_dir / name).write_bytes(b"x" * 10)
        lines.append(f"{name},{start:.3f},{end:.3f}\n")
    (run_dir / SEGMENT_LIST).write_text("".join(lines), encoding="utf-8")
    return run_dir
