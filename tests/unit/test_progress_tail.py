"""Following the ``-progress <file>`` that ffmpeg writes while yt-dlp cuts a section."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from vicecut.adapters.media.progress_tail import ProgressFileTail
from vicecut.application.progress import NullProgress
from vicecut.domain.errors import ViceCutError
from vicecut.domain.progress import BYTES_DONE, BYTES_PER_S, SECONDS_DONE, SECONDS_TOTAL, Metrics

BLOCK = "frame=10\nout_time_us={us}\ntotal_size={size}\nspeed=2.0x\nprogress={state}\n"


@dataclass
class Sink(NullProgress):
    updates: list[tuple[float | None, str | None, dict[str, float]]] = field(default_factory=list)
    fail_after: int | None = None

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        self.updates.append((fraction, detail, dict(metrics or {})))
        if self.fail_after is not None and len(self.updates) >= self.fail_after:
            raise ViceCutError("cancelled")


def wait_until(check, seconds: float = 5.0) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.05)
    raise AssertionError("condition not reached")


def test_follows_blocks_as_they_are_written(tmp_path: Path) -> None:
    path, sink = tmp_path / "p.txt", Sink()
    with ProgressFileTail(path, 100.0, sink, "the video section"):
        time.sleep(0.1)  # the file does not exist yet: nothing breaks
        with path.open("w", encoding="utf-8") as out:
            out.write(BLOCK.format(us=25_000_000, size=2_000_000, state="continue"))
            out.flush()
            wait_until(lambda: len(sink.updates) >= 1)
            out.write(BLOCK.format(us=50_000_000, size=4_000_000, state="continue"))
            out.write("frame=3\nout_time_us=7")  # half a line: waited for, not misread
            out.flush()
            wait_until(lambda: len(sink.updates) >= 2)
    first, second = sink.updates[0], sink.updates[1]
    assert first[0] == pytest.approx(0.25) and first[1] == "Downloading the video section"
    assert first[2][SECONDS_DONE] == 25.0 and first[2][SECONDS_TOTAL] == 100.0
    assert first[2][BYTES_DONE] == 2_000_000.0 and BYTES_PER_S not in first[2]
    assert second[0] == pytest.approx(0.5) and len(sink.updates) == 2


def test_what_was_written_just_before_the_end_is_still_read(tmp_path: Path) -> None:
    path, sink = tmp_path / "p.txt", Sink()
    with ProgressFileTail(path, 10.0, sink, "x"):
        path.write_text(BLOCK.format(us=10_000_000, size=1, state="end"), encoding="utf-8")
    assert sink.updates and sink.updates[-1][0] == 1.0


def test_a_cancel_from_the_sink_stops_following_and_is_recorded(tmp_path: Path) -> None:
    path, sink = tmp_path / "p.txt", Sink(fail_after=1)
    with ProgressFileTail(path, 100.0, sink, "x") as tail:
        path.write_text(
            BLOCK.format(us=1_000_000, size=1, state="continue")
            + BLOCK.format(us=2_000_000, size=2, state="continue"),
            encoding="utf-8",
        )
        wait_until(lambda: tail.cancelled)
    assert len(sink.updates) == 1


def test_an_unknown_length_leaves_the_fraction_unknown(tmp_path: Path) -> None:
    path, sink = tmp_path / "p.txt", Sink()
    with ProgressFileTail(path, 0.0, sink, "x"):
        path.write_text(BLOCK.format(us=5_000_000, size=9, state="continue"), encoding="utf-8")
        wait_until(lambda: bool(sink.updates))
    assert sink.updates[0][0] is None
