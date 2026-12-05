"""``hls_urls`` must find something recordable even when yt-dlp's own selector would not."""

from collections.abc import Mapping
from typing import Any

import pytest

from tests.fakes import make_stream
from vicecut.adapters.youtube.recorder_runs import recording_args
from vicecut.adapters.youtube.ytdlp import hls_urls
from vicecut.domain.errors import ExternalServiceError

Format = dict[str, Any]


def fmt(
    format_id: str, height: int | None, video: str = "avc1", audio: str = "mp4a", **extra: Any
) -> Format:
    return {
        "format_id": format_id,
        "url": f"https://cdn.example/{format_id}.m3u8",
        "protocol": "m3u8_native",
        "height": height,
        "vcodec": video,
        "acodec": audio,
        **extra,
    }


def video_only(format_id: str, height: int) -> Format:
    return fmt(format_id, height, audio="none")


def audio_only(format_id: str, **extra: Any) -> Format:
    """What YouTube's live manifests really contain: vcodec "none" and no acodec at all."""
    entry = fmt(format_id, None, video="none", **extra)
    entry["acodec"] = None
    return entry


class FakeExtract:
    def __init__(self, info: Mapping[str, Any]) -> None:
        self.info = info
        self.calls: list[Mapping[str, Any]] = []

    def __call__(self, url: str, options: Mapping[str, Any]) -> Mapping[str, Any]:
        self.calls.append(options)
        return self.info


def pick(formats: list[Format], **info: Any) -> tuple[str, ...]:
    return hls_urls(make_stream(), FakeExtract({"formats": formats, **info}))


def names(urls: tuple[str, ...]) -> list[str]:
    return [u.rsplit("/", 1)[1].removesuffix(".m3u8") for u in urls]


class TestMuxedStreams:
    def test_picks_the_tallest_muxed_stream_up_to_1080p(self) -> None:
        urls = pick([fmt("720", 720), fmt("1080", 1080), fmt("1440", 1440), fmt("360", 360)])
        assert names(urls) == ["1080"]

    def test_prefers_hls_over_other_protocols_at_equal_height(self) -> None:
        assert names(pick([fmt("dash", 720, protocol="https"), fmt("hls", 720)])) == ["hls"]

    def test_takes_the_smallest_stream_above_the_cap_when_nothing_fits(self) -> None:
        assert names(pick([fmt("2160", 2160), fmt("1440", 1440)])) == ["1440"]

    def test_a_muxed_stream_wins_over_separate_ones(self) -> None:
        assert names(pick([video_only("v", 1080), audio_only("a"), fmt("m", 480)])) == ["m"]


LIVE_MANIFEST = [
    audio_only("233"), audio_only("234"), video_only("269", 144), video_only("230", 360),
    video_only("311", 720), video_only("312", 1080),
]  # fmt: skip


class TestSeparateVideoAndAudio:
    """The real failure: a live manifest with only video-only and audio-only playlists."""

    def test_records_the_best_video_with_an_audio_playlist(self) -> None:
        urls = pick(LIVE_MANIFEST)
        assert names(urls)[0] == "312" and len(urls) == 2 and names(urls)[1] in {"233", "234"}

    def test_the_highest_bitrate_audio_is_chosen(self) -> None:
        formats = [video_only("v", 720), audio_only("low", abr=48), audio_only("high", abr=128)]
        assert names(pick(formats)) == ["v", "high"]

    def test_the_height_cap_still_applies_to_the_video(self) -> None:
        formats = [video_only("1440", 1440), video_only("720", 720), audio_only("a")]
        assert names(pick(formats))[0] == "720"

    def test_video_without_any_audio_is_not_recorded(self) -> None:
        with pytest.raises(ExternalServiceError, match=r"no recordable stream.*v"):
            pick([video_only("v", 1080)])


def test_falls_back_to_the_url_yt_dlp_selected() -> None:
    assert pick([], url="https://cdn.example/selected.m3u8") == (
        "https://cdn.example/selected.m3u8",
    )


def test_asks_yt_dlp_not_to_fail_on_its_own_format_selector() -> None:
    extract = FakeExtract({"formats": [fmt("720", 720)]})
    hls_urls(make_stream(), extract)
    assert extract.calls[0]["ignore_no_formats_error"] is True


def test_reports_what_was_available_when_nothing_is_recordable() -> None:
    with pytest.raises(ExternalServiceError, match=r"no recordable stream.*233"):
        pick([audio_only("233")])


class TestFfmpegArguments:
    def test_one_input_maps_video_and_optional_audio(self, tmp_path_factory: Any) -> None:
        run_dir = tmp_path_factory.mktemp("run")
        args = recording_args(["https://x/m.m3u8"], run_dir, 10)
        assert args.count("-i") == 1 and "0:a:0?" in args and "1:a:0" not in args

    def test_two_inputs_map_video_from_the_first_and_audio_from_the_second(
        self, tmp_path_factory: Any
    ) -> None:
        run_dir = tmp_path_factory.mktemp("run")
        args = recording_args(["https://x/v.m3u8", "https://x/a.m3u8"], run_dir, 10)
        assert args.count("-i") == 2 and args.count("-reconnect") == 2
        assert args[args.index("-i") + 1] == "https://x/v.m3u8"
        assert "0:v:0" in args and "1:a:0" in args
