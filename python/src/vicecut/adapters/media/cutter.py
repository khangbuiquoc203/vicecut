"""Cut a clip out of a downloaded region, frame-accurately (re-encoded: it is at most a minute).

The encoder comes from the same ``EncoderChain`` as the renderer: NVENC when the GPU can, x264
otherwise.
"""

from __future__ import annotations

from pathlib import Path

from vicecut.adapters.media.encoders import EncoderChain, VideoEncoder, x264
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.domain.errors import DomainError

_FALLBACK = x264("veryfast", 18)


class FfmpegCutter:
    def __init__(self, runner: FfmpegRunner, encoders: EncoderChain | None = None) -> None:
        self._runner = runner
        self._encoders = encoders or EncoderChain(_FALLBACK, _FALLBACK)

    def cut(self, source: Path, start_s: float, end_s: float, output: Path) -> None:
        if not 0 <= start_s < end_s:
            raise DomainError(f"bad cut: {start_s} to {end_s}")
        length = end_s - start_s

        def run(encoder: VideoEncoder) -> None:
            args = [
                "-ss", f"{start_s:.3f}", "-i", str(source),
                "-t", f"{length:.3f}",
                *encoder.args, "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output),
            ]  # fmt: skip
            self._runner.run(args, expected_s=length)

        self._encoders.encode(run)
