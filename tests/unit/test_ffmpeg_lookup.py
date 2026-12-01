"""ffmpeg is looked up when it is first used, not when the runner is built: Studio (and its demo)
must start on a machine without ffmpeg, where System health explains how to install it."""

from __future__ import annotations

import pytest

from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.domain.errors import ConfigError


def test_a_missing_ffmpeg_fails_on_first_use_not_when_built() -> None:
    runner = FfmpegRunner("no-such-ffmpeg-binary", "no-such-ffprobe-binary")
    with pytest.raises(ConfigError, match="no-such-ffmpeg-binary"):
        runner.run(["-version"])
