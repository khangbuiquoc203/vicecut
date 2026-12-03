"""The demo clips: an invented sunset scene with ViceCut's on-screen layout, made by ffmpeg."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from vicecut.bootstrap.factories.demo_media import (
    DemoScene,
    filter_path,
    hook_lines,
    make_demo_clip,
    skyline,
)


def test_hook_lines_wrap_on_words_and_keep_at_most_three() -> None:
    assert hook_lines('"Tôi bấm nhầm nút nhảy anh em ạ"') == ['"Tôi bấm nhầm nút', 'nhảy anh em ạ"']
    assert len(hook_lines("một hai ba bốn năm sáu bảy tám chín mười mười một mười hai")) == 3


def test_the_skyline_is_the_same_for_a_clip_and_differs_between_clips() -> None:
    assert skyline(2) == skyline(2)
    assert skyline(2) != skyline(3)
    for building in skyline(4):
        assert 0 <= building.x < 360 and building.height > 0


def test_paths_are_escaped_for_an_ffmpeg_filter() -> None:
    assert filter_path(Path("D:/data/fonts/a.ttf")) == "'D\\:/data/fonts/a.ttf'"


def test_a_scene_names_its_texts_and_font(tmp_path: Path) -> None:
    font = tmp_path / "Bold.ttf"
    font.write_bytes(b"")
    scene = DemoScene.of(1, "Hook ngắn", "Tí Tởn TV", font)
    graph = scene.filter_graph(tmp_path)
    assert "gradients" not in graph  # the sky is an input, the graph composes on top of it
    assert graph.count("drawtext") >= 4  # hook, two subtitle lines, the credit
    assert (tmp_path / "hook.txt").read_text(encoding="utf-8") == "Hook ngắn"
    assert "Nguồn: Tí Tởn TV" in (tmp_path / "credit.txt").read_text(encoding="utf-8")


@pytest.mark.ffmpeg
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_make_demo_clip_writes_a_playable_9_16_video(tmp_path: Path) -> None:
    video = tmp_path / "clip.mp4"
    assert make_demo_clip(video, 0, '"Ủa xe tôi đâu rồi"', "Mèo Lười Gaming")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
         "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=True, timeout=30,
    )  # fmt: skip
    assert probe.stdout.strip() == "360,640"
