"""ffmpeg -progress against the real binary: the sink gets growing figures; a cancel kills it."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.application.progress import NullProgress, use_progress
from vicecut.domain.errors import RenderError, ViceCutError
from vicecut.domain.progress import SECONDS_DONE, Metrics

pytestmark = [
    pytest.mark.ffmpeg,
    pytest.mark.skipif(
        not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="no ffmpeg"
    ),
]


@dataclass
class Sink(NullProgress):
    fractions: list[float] = field(default_factory=list)
    seconds: list[float] = field(default_factory=list)
    stop_after: int | None = None

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        self.fractions.append(fraction or 0.0)
        self.seconds.append((metrics or {}).get(SECONDS_DONE, 0.0))
        if self.stop_after is not None and len(self.fractions) >= self.stop_after:
            raise ViceCutError("stop")


def args(out: Path, seconds: int) -> list[str]:
    return [
        "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=30:duration={seconds}",
        "-c:v", "libx264", "-preset", "ultrafast", str(out),
    ]  # fmt: skip


def test_progress_grows_to_the_end_of_the_output(tmp_path: Path) -> None:
    sink = Sink()
    with use_progress(sink):
        FfmpegRunner().run(args(tmp_path / "a.mp4", 4), expected_s=4.0)
    assert (tmp_path / "a.mp4").stat().st_size > 0
    assert sink.fractions and sink.fractions == sorted(sink.fractions)
    assert max(sink.fractions) == pytest.approx(1.0, abs=0.05)
    assert max(sink.seconds) == pytest.approx(4.0, abs=0.2)


def test_a_failing_ffmpeg_still_raises_with_its_stderr(tmp_path: Path) -> None:
    with pytest.raises(RenderError, match="ffmpeg failed"):
        FfmpegRunner().run(
            ["-i", str(tmp_path / "missing.mp4"), str(tmp_path / "o.mp4")], expected_s=2.0
        )


def test_an_error_from_the_sink_stops_ffmpeg(tmp_path: Path) -> None:
    sink = Sink(stop_after=1)
    with use_progress(sink), pytest.raises(ViceCutError, match="stop"):
        FfmpegRunner().run(args(tmp_path / "b.mp4", 60), expected_s=60.0)
