"""The clip grid's stills: made once next to the clip, again only when the clip is newer."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from vicecut.adapters.media.thumbnails import ClipThumbnails


class FakeFfmpeg:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(
        self, args: Sequence[str], cwd: Path | None = None, expected_s: float | None = None
    ) -> None:
        self.calls.append(list(args))
        Path(args[-1]).write_bytes(b"jpeg")


def test_the_still_is_made_once_and_again_after_a_new_render(tmp_path: Path) -> None:
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"mp4")
    ffmpeg = FakeFfmpeg()
    thumbnails = ClipThumbnails(ffmpeg)  # type: ignore[arg-type]  # a test fake
    still = thumbnails.of(str(video))
    assert still == str(tmp_path / "clip.thumb.jpg") and Path(still).read_bytes() == b"jpeg"
    assert ffmpeg.calls[0][:4] == ["-ss", "1.0", "-i", str(video)]
    thumbnails.of(str(video))
    assert len(ffmpeg.calls) == 1  # cached
    later = Path(still).stat().st_mtime + 10
    os.utime(video, (later, later))  # the clip was rendered again (a new hook)
    thumbnails.of(str(video))
    assert len(ffmpeg.calls) == 2
