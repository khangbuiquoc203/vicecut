"""DASH sections: the fragment index is read, only the covering bytes are fetched, the window's
offset is exact; and the footage adapter takes this way first, with ffmpeg reading as a fallback."""

from __future__ import annotations

import struct
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.fakes import make_stream
from vicecut.adapters.media.encoders import EncoderChain, x264
from vicecut.adapters.youtube import vod_footage
from vicecut.adapters.youtube.dash_sections import (
    DashSections,
    IndexTooLongError,
    NoDashIndexError,
    byte_chunks,
    covering,
    parse_index,
)
from vicecut.adapters.youtube.vod_footage import YtDlpVodFootage, dash_format
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import TimeWindow


def box(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(body), kind) + body


def fmp4(fragments: int = 3, size: int = 100, duration_ms: int = 5000, padding: int = 0) -> bytes:
    """ftyp + moov + sidx (v0, 1 kHz) + the fragments, each ``size`` bytes of its own byte value."""
    refs = b"".join(struct.pack(">III", size, duration_ms, 0) for _ in range(fragments))
    sidx = box(b"sidx", struct.pack(">BxxxIIIIHH", 0, 1, 1000, 0, 0, 0, fragments) + refs)
    head = box(b"ftyp", b"isom" * 2) + box(b"moov", b"\0" * (8 + padding)) + sidx
    return head + b"".join(bytes([65 + i % 26]) * size for i in range(fragments))


class TestIndex:
    def test_fragments_get_their_times_and_byte_offsets(self) -> None:
        data = fmp4()
        index = parse_index(data)
        assert [f.start_s for f in index.fragments] == [0.0, 5.0, 10.0]
        first = index.fragments[0]
        assert data[first.offset : first.offset + first.size] == b"A" * 100
        assert data[: index.init_end].endswith(b"\0" * 8)  # the moov box closes the init

    def test_a_version_1_index_reads_64_bit_times(self) -> None:
        refs = struct.pack(">III", 50, 2000, 0)
        body = struct.pack(">BxxxIIQQHH", 1, 1, 1000, 3000, 0, 0, 1) + refs
        data = box(b"ftyp", b"isom") + box(b"moov", b"") + box(b"sidx", body) + b"Z" * 50
        assert parse_index(data).fragments[0].start_s == 3.0

    def test_no_index_or_an_index_beyond_the_head(self) -> None:
        with pytest.raises(NoDashIndexError):
            parse_index(box(b"ftyp", b"isom") + box(b"moov", b""))
        full = fmp4(fragments=50)
        with pytest.raises(IndexTooLongError) as caught:
            parse_index(full[:100])
        assert caught.value.needed > 100

    def test_covering_adds_a_small_margin(self) -> None:
        index = parse_index(fmp4())
        assert [f.start_s for f in covering(index, TimeWindow(6.0, 9.0))] == [5.0]
        assert [f.start_s for f in covering(index, TimeWindow(4.5, 9.0))] == [0.0, 5.0]

    def test_byte_chunks_cover_the_range_exactly(self) -> None:
        assert byte_chunks(0, 9, size=4) == [(0, 3), (4, 7), (8, 9)]
        assert byte_chunks(10, 10, size=4) == [(10, 10)]


class TestDownload:
    def test_only_init_and_the_covering_fragments_are_kept(self, tmp_path: Path) -> None:
        data, asked = fmp4(), []

        def ranged(start: int, end: int) -> bytes:
            asked.append((start, end))
            return data[start : end + 1]

        section = DashSections().download(ranged, TimeWindow(6.0, 9.0), tmp_path / "v.mp4")
        index = parse_index(data)
        assert section.offset_s == pytest.approx(1.0)
        assert section.path.read_bytes() == data[: index.init_end] + b"B" * 100
        assert asked[1] == (index.fragments[1].offset, index.fragments[1].offset + 99)

    def test_a_long_index_is_fetched_in_full(self, tmp_path: Path) -> None:
        data = fmp4(fragments=6000, size=10, duration_ms=1000)  # the index alone is > 64 KB

        def ranged(start: int, end: int) -> bytes:
            return data[start : end + 1]

        section = DashSections().download(ranged, TimeWindow(4000.0, 4002.0), tmp_path / "v.mp4")
        assert section.offset_s == pytest.approx(1.0)

    def test_a_window_past_the_end_is_an_error(self, tmp_path: Path) -> None:
        data = fmp4()
        with pytest.raises(ExternalServiceError):
            DashSections().download(
                lambda a, b: data[a : b + 1], TimeWindow(60, 70), tmp_path / "x"
            )


class FakeYdl:
    """``YoutubeDL`` for the fragment path: chooses formats, serves byte ranges."""

    def __init__(self, files: Mapping[str, bytes], fail: bool = False) -> None:
        self.files = files
        self.fail = fail
        self.ranges: list[str] = []

    def __enter__(self) -> FakeYdl:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def process_ie_result(self, info: dict[str, Any], download: bool) -> dict[str, Any]:
        if self.fail:
            raise FakeError("Requested format is not available")
        return {"requested_formats": [{"format_id": "135"}, {"format_id": "140"}]}

    def dl(self, name: str, fmt: dict[str, Any]) -> bool:
        start, end = (int(x) for x in fmt["http_headers"]["Range"][6:].split("-"))
        self.ranges.append(f"{fmt['format_id']}:{start}-{end}")
        assert "downloader_options" not in fmt
        Path(name).write_bytes(self.files[fmt["format_id"]][start : end + 1])
        return True


class FakeError(Exception):
    pass


class _Runner:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(self, args: list[str], cwd: object = None, expected_s: float | None = None) -> None:
        self.calls.append(args)
        Path(args[-1]).write_bytes(b"mp4")


def footage_with(monkeypatch: pytest.MonkeyPatch, ydl: FakeYdl) -> tuple[YtDlpVodFootage, _Runner]:
    fake = SimpleNamespace(
        YoutubeDL=lambda options: ydl,
        utils=SimpleNamespace(DownloadError=FakeError, download_range_func=lambda *a: a),
    )
    monkeypatch.setattr(
        vod_footage, "require", lambda module, _p: fake.utils if "." in module else fake
    )
    runner = _Runner()
    chain = EncoderChain(x264("veryfast", 18), x264("veryfast", 18))
    footage = YtDlpVodFootage(local_cut=(runner, chain))  # type: ignore[arg-type]  # a test fake
    footage._cache.get("abc", lambda: {"id": "abc", "formats": []})
    return footage, runner


class TestFootageFromFragments:
    def test_the_window_is_cut_locally_from_the_fragments(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ydl = FakeYdl({"135": fmp4(), "140": fmp4(fragments=2, duration_ms=10_000)})
        footage, runner = footage_with(monkeypatch, ydl)
        path = footage.fetch_at(make_stream("abc"), TimeWindow(6.0, 9.0), tmp_path, 480)
        assert path.name == "source.mp4" and path.read_bytes() == b"mp4"
        args = runner.calls[0]
        assert args[args.index("-ss") + 1] == "1.000"  # inside the joined video fragments
        assert args[args.index("-t") + 1] == "3.000"
        assert not list(tmp_path.glob("*.video.mp4")) and not list(tmp_path.glob("*.range"))
        assert all(r.startswith(("135:", "140:")) for r in ydl.ranges)

    def test_without_fragmented_formats_ffmpeg_reads_the_section(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        footage, runner = footage_with(monkeypatch, FakeYdl({}, fail=True))
        with pytest.raises(AttributeError):  # the fake has no ffmpeg path: it was reached
            footage.fetch_at(make_stream("abc"), TimeWindow(6.0, 9.0), tmp_path, 480)
        assert runner.calls == []

    def test_the_format_asks_for_h264_and_the_original_audio(self) -> None:
        assert "[vcodec^=avc1][height<=480]" in dash_format(480)
        assert "format_note*=original" in dash_format(480) and "<=1080" in dash_format(4320)
