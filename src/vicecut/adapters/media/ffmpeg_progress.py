"""Parser for ffmpeg's ``-progress pipe:1`` output (``key=value`` lines, one block per update,
each ending in ``progress=continue`` or ``progress=end``)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FfmpegSample:
    out_time_s: float
    speed_x: float | None  # how many times faster than real time
    total_size: int | None = None  # bytes written so far


class FfmpegProgressParser:
    def __init__(self) -> None:
        self._block: dict[str, str] = {}

    def feed(self, line: str) -> FfmpegSample | None:
        """One output line; a sample comes back when a block is complete."""
        key, _, value = line.strip().partition("=")
        if not key:
            return None
        self._block[key] = value
        if key != "progress":
            return None
        block, self._block = self._block, {}
        return _sample(block)


def _sample(block: dict[str, str]) -> FfmpegSample | None:
    micros = _int(block.get("out_time_us")) or _int(block.get("out_time_ms"))
    if micros is None:  # ffmpeg prints N/A before the first frame
        return None
    return FfmpegSample(
        micros / 1_000_000, _speed(block.get("speed")), _int(block.get("total_size"))
    )


def _int(value: str | None) -> int | None:
    try:
        return int(value) if value else None
    except ValueError:
        return None


def _speed(value: str | None) -> float | None:
    try:
        return float(value.rstrip("x").strip()) if value and value != "N/A" else None
    except ValueError:
        return None
