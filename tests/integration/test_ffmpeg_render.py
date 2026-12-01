"""Renders real files with the local ffmpeg. Skipped when ffmpeg/ffprobe are missing."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.fakes import FakeClock, make_stream
from vicecut.adapters.media.ass import CaptionStyle
from vicecut.adapters.media.faces import YuNetFaces
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.renderer import FfmpegClipRenderer, RenderSettings
from vicecut.adapters.media.webcam import OverlayWebcamFinder
from vicecut.adapters.youtube.recorder import META_FILE, RecorderSettings, RingBufferFootage
from vicecut.application.ports import RenderRequest
from vicecut.domain.errors import ConfigError
from vicecut.domain.models import LayoutKind, TimeWindow, Transcript, Word
from vicecut.domain.screen import ScreenArea, Webcam

pytestmark = [
    pytest.mark.ffmpeg,
    pytest.mark.skipif(
        not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="no ffmpeg"
    ),
]

WORDS = tuple(
    Word(text, i * 0.5, i * 0.5 + 0.45)
    for i, text in enumerate(["trời", "ơi", "pha", "này", "đỉnh", "thật", "sự", "anh", "em", "ạ"])
)


def make_source(path: Path, seconds: int = 6, rate: int = 30) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size=1920x1080:rate={rate}:duration={seconds}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:duration={seconds}",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        check=True,
    )
    return path


WEBCAM = Webcam(ScreenArea(0.005, 0.4, 0.21, 0.39), ScreenArea(0.08, 0.53, 0.055, 0.136))


def probe(path: Path) -> dict:  # type: ignore[type-arg]
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(out)


@pytest.mark.parametrize(
    ("webcam", "forced", "expected"),
    [
        (None, None, LayoutKind.BLUR_BACKGROUND),
        (WEBCAM, None, LayoutKind.FACECAM_STACK),
        (WEBCAM, LayoutKind.CENTER_CROP, LayoutKind.CENTER_CROP),
    ],
)
def test_render_produces_vertical_clip_with_audio(
    tmp_path: Path, webcam: Webcam | None, forced: LayoutKind | None, expected: LayoutKind
) -> None:
    source = make_source(tmp_path / "source.mp4")
    settings = RenderSettings(caption_style=CaptionStyle(font="DejaVu Sans"), forced_layout=forced)
    renderer = FfmpegClipRenderer(FfmpegRunner(), settings)
    request = RenderRequest(
        "m1",
        source,
        Transcript(WORDS, "vi"),
        "Không ai ngờ được 😱",
        "Độ Test",
        tmp_path / "out.mp4",
        webcam,
    )
    result = renderer.render(request)
    assert result.layout is expected
    streams = probe(result.path)["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (1080, 1920)
    assert any(s["codec_type"] == "audio" for s in streams)
    assert 5.5 <= result.duration_s <= 6.5


def test_a_60_fps_source_becomes_a_30_fps_clip(tmp_path: Path) -> None:
    """The extra frames are dropped before the filters (half the work), and the clip is 30 fps."""
    source = make_source(tmp_path / "source.mp4", seconds=3, rate=60)
    renderer = FfmpegClipRenderer(
        FfmpegRunner(), RenderSettings(caption_style=CaptionStyle(font="DejaVu Sans"))
    )
    request = RenderRequest("m1", source, Transcript(WORDS, "vi"), "Hook", "Độ", tmp_path / "o.mp4")
    video = next(
        s for s in probe(renderer.render(request).path)["streams"] if s["codec_type"] == "video"
    )
    assert video["r_frame_rate"] == "30/1"
    assert 85 <= int(video["nb_frames"]) <= 95


def test_ring_buffer_cuts_window_from_recorded_segments(tmp_path: Path) -> None:
    stream = make_stream("live1", live=True)
    started_at = FakeClock().now().timestamp()
    directory = tmp_path / "rec" / stream.video_id / str(int(started_at))  # one recorder run
    directory.mkdir(parents=True)
    source = make_source(tmp_path / "long.mp4", seconds=12)
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-c",
            "copy",
            "-f",
            "segment",
            "-segment_time",
            "4",
            "-segment_list",
            str(directory / "segments.csv"),
            "-segment_list_type",
            "csv",
            "-reset_timestamps",
            "1",
            str(directory / "seg_%06d.ts"),
        ],
        check=True,
    )
    (directory / META_FILE).write_text(json.dumps({"started_at": started_at}))
    footage = RingBufferFootage(
        RecorderSettings(tmp_path / "rec", wait_for_footage_s=0), FfmpegRunner()
    )
    workdir = tmp_path / "work"
    workdir.mkdir()
    clip = footage.fetch(stream, TimeWindow(started_at + 3, started_at + 9), workdir)
    duration = float(
        next(s for s in probe(clip)["streams"] if s["codec_type"] == "video")["duration"]
    )
    assert 5.5 <= duration <= 6.5


def test_a_test_pattern_has_no_webcam(tmp_path: Path) -> None:
    footage = [make_source(tmp_path / f"s{i}.mp4", seconds=2) for i in range(3)]
    assert OverlayWebcamFinder().find(footage) is None
    assert OverlayWebcamFinder().find(footage[:0]) is None  # too few frames to tell


def test_a_missing_face_model_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        YuNetFaces(tmp_path / "none.onnx")
