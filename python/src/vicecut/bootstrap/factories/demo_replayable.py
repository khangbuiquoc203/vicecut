"""The demo with a stopped clock, counting IDs, a fixed preview picture and jobs that finish before
their request returns, so every start on every machine answers the same way.

``vicecut serve --demo --replayable`` runs it: the Rust port records the API against it and replays
the recording against the Rust binary, which needs the same IDs in the URLs and the same times in
the answers.
"""

from __future__ import annotations

import struct
import zlib
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path

from vicecut.adapters.system import CountingIds, FixedClock
from vicecut.application.ports import FramePreviewer
from vicecut.application.use_cases.job_pools import InlineJobs, JobScheduler
from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.domain.app_settings import AppSettings

DEMO_INSTANT = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
PREVIEW_SIZE = (90, 160)  # 9:16, like a clip
PREVIEW_RGB = (18, 16, 14)


def solid_png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """A one-colour PNG whose bytes depend on nothing else: the image data goes in deflate's
    "stored" blocks (no compression), so the zlib version on the machine plays no part."""
    rows = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    blocks = [rows[i : i + 0xFFFF] for i in range(0, len(rows), 0xFFFF)] or [b""]
    deflate = b"".join(
        bytes([i == len(blocks) - 1]) + struct.pack("<HH", len(b), len(b) ^ 0xFFFF) + b
        for i, b in enumerate(blocks)
    )
    stream = b"\x78\x01" + deflate + struct.pack(">I", zlib.adler32(rows))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    chunks = _chunk(b"IHDR", header) + _chunk(b"IDAT", stream) + _chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + chunks


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


class FixedFramePreviewer:
    """The same picture for any settings: ffmpeg's PNG bytes differ from one build to another."""

    def preview(self, settings: AppSettings, source: Path | None) -> bytes:
        return solid_png(*PREVIEW_SIZE, PREVIEW_RGB)


class ReplayableDemoAdapters(DemoStudioAdapters):
    def __init__(self, data_dir: Path | None = None) -> None:
        super().__init__(data_dir, step_s=0.0)

    @cached_property
    def clock(self) -> FixedClock:
        return FixedClock(DEMO_INSTANT)

    @cached_property
    def ids(self) -> CountingIds:
        return CountingIds()

    def frame_previewer(self) -> FramePreviewer:
        return FixedFramePreviewer()

    def job_scheduler(self) -> JobScheduler:
        return InlineJobs()
