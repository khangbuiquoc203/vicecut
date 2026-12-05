"""The yt-dlp footage adapter: formats are extracted once, retries start clean, heights are applied;
and the failed-challenge warning is noticed. yt-dlp itself is replaced by a small fake."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.fakes import make_stream
from tests.unit.test_vod_regions import Notes
from vicecut.adapters.youtube import vod_footage
from vicecut.adapters.youtube.challenge import HINT, ChallengeWatch
from vicecut.adapters.youtube.vod_footage import (
    INFO_TTL_S,
    YtDlpVodFootage,
    _InfoCache,
    vod_format,
)
from vicecut.application.progress import use_progress
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import TimeWindow


class FakeDownloadError(Exception):
    pass


class FakeYtDlp:
    """Stands in for the ``yt_dlp`` module and ``yt_dlp.utils``."""

    def __init__(self, fail_downloads: int = 0) -> None:
        self.extractions = 0
        self.downloads: list[dict[str, Any]] = []
        self.fail_downloads = fail_downloads
        self.utils = SimpleNamespace(
            DownloadError=FakeDownloadError, download_range_func=lambda *a: ("ranges", a)
        )
        outer = self

        class YoutubeDL:
            def __init__(self, options: dict[str, Any]) -> None:
                self.options = options

            def __enter__(self) -> YoutubeDL:
                return self

            def __exit__(self, *exc: object) -> None:
                return None

            def extract_info(self, url: str, download: bool, process: bool) -> dict[str, Any]:
                assert download is False and process is False
                outer.extractions += 1
                return {"id": "vid", "formats": [{"format_id": "1"}]}

            def process_ie_result(self, info: dict[str, Any], download: bool) -> None:
                outer.downloads.append(self.options)
                if outer.fail_downloads > 0:
                    outer.fail_downloads -= 1
                    raise FakeDownloadError("ffmpeg crashed")
                template = str(self.options["outtmpl"]).replace("%(ext)s", "mp4")
                Path(template).write_bytes(b"video")

        self.YoutubeDL = YoutubeDL


def patched(monkeypatch: pytest.MonkeyPatch, fake: FakeYtDlp) -> None:
    def require(module: str, _package: str) -> Any:
        return fake.utils if module == "yt_dlp.utils" else fake

    monkeypatch.setattr(vod_footage, "require", require)


WINDOW = TimeWindow(100.0, 160.0)


class TestFootage:
    def test_formats_are_extracted_once_for_many_sections(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeYtDlp()
        patched(monkeypatch, fake)
        footage = YtDlpVodFootage()
        (tmp_path / "a").mkdir()
        (tmp_path / "b").mkdir()
        footage.fetch_at(make_stream(), WINDOW, tmp_path / "a", 480)
        footage.fetch_at(make_stream(), TimeWindow(300.0, 340.0), tmp_path / "b", 1080, "clip_hd")
        assert fake.extractions == 1 and len(fake.downloads) == 2
        assert (tmp_path / "a" / "source.mp4").exists() and (
            tmp_path / "b" / "clip_hd.mp4"
        ).exists()

    def test_the_height_picks_the_format_and_the_range_is_the_window(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeYtDlp()
        patched(monkeypatch, fake)
        YtDlpVodFootage().fetch_at(make_stream(), WINDOW, tmp_path, 480)
        options = fake.downloads[0]
        assert options["format"] == "bv*[height<=480]+ba/b[height<=480]/b"
        assert options["download_ranges"] == ("ranges", (None, [(100.0, 160.0)]))
        assert vod_format(4320) == vod_format(1080)  # never above 1080

    def test_a_crash_is_retried_from_scratch_with_fresh_formats(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeYtDlp(fail_downloads=1)
        patched(monkeypatch, fake)
        (tmp_path / "source.part.mp4").write_bytes(b"partial")
        path = YtDlpVodFootage().fetch(make_stream(), WINDOW, tmp_path)
        assert path.name == "source.mp4" and fake.extractions == 2 and len(fake.downloads) == 2
        assert not (tmp_path / "source.part.mp4").exists()

    def test_giving_up_raises_the_domain_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        patched(monkeypatch, FakeYtDlp(fail_downloads=5))
        with pytest.raises(ExternalServiceError, match="VOD download failed"):
            YtDlpVodFootage(attempts=2).fetch(make_stream(), WINDOW, tmp_path)


class TestInfoCache:
    def test_entries_expire_and_can_be_dropped(self) -> None:
        now = [0.0]
        loads: list[int] = []
        cache = _InfoCache(clock=lambda: now[0])

        def load() -> dict[str, Any]:
            loads.append(1)
            return {"n": len(loads)}

        cache.get("v", load)
        cache.get("v", load)
        assert len(loads) == 1
        now[0] = INFO_TTL_S + 1
        cache.get("v", load)
        assert len(loads) == 2
        cache.drop("v")
        cache.drop("missing")
        cache.get("v", load)
        assert len(loads) == 3


class TestChallengeWatch:
    @pytest.mark.parametrize(
        "message",
        [
            "[youtube] abc: n challenge solving failed: Some formats may be missing",
            "[jsc] Error solving n challenge request using deno provider",
        ],
    )
    def test_a_failed_challenge_is_reported_to_the_job_log(self, message: str) -> None:
        watch, notes = ChallengeWatch(), Notes()
        for call in (watch.debug, watch.info, watch.error):
            call("noise")
        watch.warning(message)
        with use_progress(notes):
            watch.report()
        assert watch.failed and notes.lines == [HINT]

    def test_other_warnings_say_nothing(self) -> None:
        watch, notes = ChallengeWatch(), Notes()
        watch.warning("some formats may be missing")
        with use_progress(notes):
            watch.report()
        assert not watch.failed and notes.lines == []


def test_the_callable_type_is_what_yt_dlp_expects() -> None:
    assert isinstance(vod_format, Callable)
