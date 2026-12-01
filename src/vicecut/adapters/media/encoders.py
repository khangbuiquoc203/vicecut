"""Which H.264 encoder renders the clips: the GPU's (NVENC) when it works, otherwise x264.

NVENC encodes a 1080x1920 clip several times faster than x264 and leaves the CPU free. Whether it
works is only known by trying (the driver, the card and the ffmpeg build all have to agree), so one
tiny test encode decides once per process, and a failed render falls back to x264 for good.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.domain.errors import ConfigError, RenderError

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class VideoEncoder:
    name: str
    args: tuple[str, ...]


def x264(preset: str, crf: int) -> VideoEncoder:
    return VideoEncoder("libx264", ("-c:v", "libx264", "-preset", preset, "-crf", str(crf)))


def nvenc(crf: int) -> VideoEncoder:
    """About x264's file size at the same CRF, with a higher SSIM (measured on a 45 s 1080p60
    clip: x264 veryfast CRF 20 = 29 MB / SSIM 0.989, NVENC p5 CQ 26 = 32 MB / 0.991).

    Decoding stays on the CPU: NVDEC was measured slower here (the frames come back to memory for
    the crop, scale and caption filters) and no faster for a plain cut; see ADR 0007."""
    quality = ("-rc", "vbr", "-cq", str(crf + NVENC_CQ_OFFSET), "-b:v", "0")
    return VideoEncoder("h264_nvenc", ("-c:v", "h264_nvenc", "-preset", "p5", *quality))


NVENC_CQ_OFFSET = 6
_PROBE = (
    "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=0.2:r=30",
    "-c:v", "h264_nvenc", "-pix_fmt", "yuv420p", "-f", "null", "-",
)  # fmt: skip
_lock = threading.Lock()
_works: dict[str, bool] = {}


def gpu_encoding_works(runner: FfmpegRunner) -> bool:
    """One test encode per process (about a second); the answer is remembered. Without ffmpeg
    (Studio still starts, System health explains) the answer is no, and asked again next time."""
    with _lock:
        if "nvenc" not in _works:
            try:
                runner.capture(list(_PROBE), timeout_s=30)
                _works["nvenc"] = True
            except ConfigError:
                return False  # no ffmpeg at all: the render says so; not remembered
            except RenderError as exc:
                log.info("NVENC not available, rendering with x264: %s", str(exc)[:200])
                _works["nvenc"] = False
        return _works["nvenc"]


class EncoderChain:
    """The preferred encoder first; after it fails once, only the fallback is used."""

    def __init__(self, preferred: VideoEncoder, fallback: VideoEncoder) -> None:
        self._order = [preferred, fallback] if preferred != fallback else [fallback]
        self._lock = threading.Lock()

    def encode(self, run: Callable[[VideoEncoder], None]) -> VideoEncoder:
        """Calls ``run`` with each encoder until one succeeds; returns the one that did."""
        for encoder in self._snapshot():
            try:
                run(encoder)
                return encoder
            except RenderError as exc:
                if encoder is self._last():
                    raise
                log.warning("%s failed, falling back: %s", encoder.name, str(exc)[:200])
                with self._lock:
                    self._order = self._order[1:]
        raise RenderError("no encoder left")  # unreachable: the last one raises

    def _snapshot(self) -> list[VideoEncoder]:
        with self._lock:
            return list(self._order)

    def _last(self) -> VideoEncoder:
        with self._lock:
            return self._order[-1]
