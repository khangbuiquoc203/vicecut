"""A section of a YouTube video from its DASH files: only the bytes that cover it.

Measured (2026-11-26): ffmpeg reading a section straight from YouTube was held to about the
playback speed (88 s for a 114 s section), while yt-dlp's own downloader fetched the same file at
7-8 MB/s. YouTube's DASH MP4/M4A files are fragmented and start with an index (``sidx``) that gives
every fragment's time and byte size, on the same timeline as the player (and so as the chat, the
comments and the loudness). So: fetch the head (init + index), pick the fragments covering the
window, fetch just those bytes with yt-dlp's downloader, and let ffmpeg cut the exact window
locally.
(The HLS playlists were tried first and dropped: their timeline drifts 3-6 s from the player's.)
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from vicecut.adapters.media.encoders import EncoderChain, VideoEncoder
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import TimeWindow

HEAD_BYTES = 65_536  # init + index of a few hours of video; longer indexes are fetched in full
MARGIN_S = 1.0
CHUNK_BYTES = 4 * 1024 * 1024  # YouTube serves short requests at full speed
Ranged = Callable[[int, int], bytes]  # bytes [start, end] of one format


class NoDashIndexError(ExternalServiceError):
    """The file has no usable index: the caller uses another way."""


@dataclass(frozen=True, slots=True)
class Fragment:
    start_s: float
    duration_s: float
    offset: int
    size: int


@dataclass(frozen=True, slots=True)
class TrackIndex:
    init_end: int  # bytes [0, init_end) are ftyp + moov
    fragments: tuple[Fragment, ...]


@dataclass(frozen=True, slots=True)
class Section:
    """The fragments of one track joined behind its init, and where the window starts in them."""

    path: Path
    offset_s: float


def boxes(data: bytes) -> Iterator[tuple[bytes, int, int]]:
    """``(type, start, size)`` of the top-level ISO-BMFF boxes that ``data`` holds the header of."""
    at = 0
    while at + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[at : at + 8])
        if size < 8:
            return
        yield kind, at, size
        at += size


def parse_index(head: bytes) -> TrackIndex:
    """Raises ``NoDashIndexError`` when there is no ``moov`` + ``sidx``, and reports the bytes
    needed (as ``needed``) when the index goes beyond ``head``."""
    found = {kind: (start, size) for kind, start, size in boxes(head)}
    if b"moov" not in found or b"sidx" not in found:
        raise NoDashIndexError("no fragment index in this file")
    moov_start, moov_size = found[b"moov"]
    sidx_start, sidx_size = found[b"sidx"]
    if sidx_start + sidx_size > len(head):
        raise IndexTooLongError(sidx_start + sidx_size)
    body = head[sidx_start + 8 : sidx_start + sidx_size]
    return TrackIndex(moov_start + moov_size, _fragments(body, sidx_start + sidx_size))


class IndexTooLongError(NoDashIndexError):
    def __init__(self, needed: int) -> None:
        super().__init__(f"the index needs {needed} bytes")
        self.needed = needed


def _fragments(sidx: bytes, anchor: int) -> tuple[Fragment, ...]:
    version = sidx[0]
    timescale = struct.unpack(">I", sidx[8:12])[0]
    if version == 0:
        earliest, first_offset = struct.unpack(">II", sidx[12:20])
        rest = 20
    else:
        earliest, first_offset = struct.unpack(">QQ", sidx[12:28])
        rest = 28
    count = struct.unpack(">H", sidx[rest + 2 : rest + 4])[0]
    fragments, clock, offset = [], earliest, anchor + first_offset
    for i in range(count):
        size_word, duration = struct.unpack(">II", sidx[rest + 4 + 12 * i : rest + 12 + 12 * i])
        size = size_word & 0x7FFF_FFFF
        fragments.append(Fragment(clock / timescale, duration / timescale, offset, size))
        clock, offset = clock + duration, offset + size
    return tuple(fragments)


def covering(index: TrackIndex, window: TimeWindow) -> list[Fragment]:
    start, end = window.start - MARGIN_S, window.end + MARGIN_S
    return [f for f in index.fragments if f.start_s + f.duration_s > start and f.start_s < end]


def byte_chunks(start: int, end: int, size: int = CHUNK_BYTES) -> list[tuple[int, int]]:
    """``[start, end]`` (inclusive) in pieces of at most ``size`` bytes."""
    return [(at, min(at + size, end + 1) - 1) for at in range(start, end + 1, size)]


class DashSections:
    def download(self, ranged: Ranged, window: TimeWindow, target: Path) -> Section:
        """Writes init + the fragments covering ``window`` to ``target``."""
        head = ranged(0, HEAD_BYTES - 1)
        try:
            index = parse_index(head)
        except IndexTooLongError as longer:
            head = ranged(0, longer.needed - 1)
            index = parse_index(head)
        needed = covering(index, window)
        if not needed:
            raise ExternalServiceError(f"no fragment covers {window.start:.0f}-{window.end:.0f} s")
        last = needed[-1]
        body = ranged(needed[0].offset, last.offset + last.size - 1)
        target.write_bytes(head[: index.init_end] + body)
        return Section(target, window.start - needed[0].start_s)


@dataclass(frozen=True, slots=True)
class CutJob:
    video: Section
    audio: Section
    length_s: float
    output: Path  # an MP4


def cut_sections(runner: FfmpegRunner, encoders: EncoderChain, job: CutJob) -> None:
    """The exact window out of the joined video and audio fragments."""

    def run(encoder: VideoEncoder) -> None:
        args = [
            "-ss", f"{job.video.offset_s:.3f}", "-i", str(job.video.path),
            "-ss", f"{job.audio.offset_s:.3f}", "-i", str(job.audio.path),
            "-t", f"{job.length_s:.3f}", "-map", "0:v:0", "-map", "1:a:0",
            *encoder.args, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(job.output),
        ]  # fmt: skip
        runner.run(args, expected_s=job.length_s)

    encoders.encode(run)
