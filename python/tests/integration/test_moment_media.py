"""Loudness measuring and clip cutting against the real ffmpeg. Skipped without ffmpeg."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from vicecut.adapters.media.cutter import FfmpegCutter
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.loudness import _FILTER, parse_levels
from vicecut.domain.errors import DomainError
from vicecut.domain.loudness import LoudnessConfig, loudness_peaks

pytestmark = [
    pytest.mark.ffmpeg,
    pytest.mark.skipif(
        not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="no ffmpeg"
    ),
]


def make_audio(path: Path) -> None:
    """40 s: a quiet hum, then 5 s ten times louder (20 dB) at 25 s, then quiet again."""
    graph = "sine=frequency=220:duration=40,volume='if(between(t,25,30),1.0,0.1)':eval=frame"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            graph,
            str(path),
        ],
        check=True,
    )


def test_the_astats_filter_gives_one_level_per_second_and_the_shout_stands_out(
    tmp_path: Path,
) -> None:
    audio = tmp_path / "a.wav"
    make_audio(audio)
    runner = FfmpegRunner()
    output = runner.capture(
        ["-i", str(audio), "-vn", "-ac", "1", "-af", _FILTER, "-f", "null", "-"]
    )
    levels = parse_levels(output)
    assert 39 <= len(levels) <= 41
    assert max(levels[25:30]) - max(levels[5:20]) > 15  # the loud part is about 20 dB higher
    peaks = loudness_peaks(levels, LoudnessConfig(baseline_window_s=30, music_std_db=0.0))
    assert peaks and 24 <= peaks[0].center_s <= 31


def test_the_cutter_makes_a_clip_of_the_requested_length(tmp_path: Path) -> None:
    source, clip = tmp_path / "s.mp4", tmp_path / "c.mp4"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
         "testsrc2=size=320x180:rate=30:duration=8", "-f", "lavfi", "-i", "sine=duration=8",
         "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(source)],
        check=True,
    )  # fmt: skip
    FfmpegCutter(FfmpegRunner()).cut(source, 2.0, 5.5, clip)
    info = FfmpegRunner().probe(clip)
    assert info.has_audio and info.duration_s == pytest.approx(3.5, abs=0.2)
    assert not (tmp_path / "x.mp4").exists()
    with pytest.raises(DomainError):
        FfmpegCutter(FfmpegRunner()).cut(source, 5.0, 2.0, clip)
