"""Settings > Rendering > Preview frame: one PNG styled exactly like a rendered clip.

The background is a blurred frame of a recent clip (its own burned-in subtitles stay unreadable)
or a plain colour; on top: the sample hook, the credit and one Vietnamese subtitle line, drawn by
libass with the same ``build_ass`` the renderer uses.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from vicecut.adapters.media.ass import CaptionStyle, Overlay, build_ass
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.models import Word

CAPTIONS_FILE = "captions.ass"
FONTS_SUBDIR = "fonts"
OUTPUT_FILE = "preview.png"
SAMPLE_HOOK = "Pha cứu thua không tưởng 😱"
SAMPLE_STREAMER = "Mèo Lười Gaming"
SAMPLE_LINE = ("Ủa", "xe", "tôi", "đâu", "rồi", "anh", "em")
_BACKGROUND = "color=c=0x2b2b2b:s=1080x1920:d=3"
_FRAME_FILTER = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2"


def caption_style(s: AppSettings) -> CaptionStyle:
    r = s.render
    return CaptionStyle(
        font=r.font,
        font_size=r.font_size,
        primary=r.primary_colour,
        highlight=r.highlight_colour,
        hook_size=r.hook_font_size,
        hook_line_chars=s.ai.hook_max_chars // 2 + 1,
        uppercase=r.uppercase,
        max_chars=r.max_line_chars,
    )


class FfmpegFramePreviewer:
    def __init__(self, runner: FfmpegRunner, workdir: Path, fonts_dir: Path | None) -> None:
        self._runner = runner  # built with a short timeout
        self._workdir = workdir
        self._fonts_dir = fonts_dir

    def preview(self, settings: AppSettings, source: Path | None) -> bytes:
        self._workdir.mkdir(parents=True, exist_ok=True)
        (self._workdir / CAPTIONS_FILE).write_text(_sample_ass(settings), encoding="utf-8")
        frame = f"{_FRAME_FILTER},{self._subtitle_filter()}"
        source_args = (
            ["-ss", "1", "-t", "3", "-i", str(source)]
            if source
            else ["-f", "lavfi", "-i", _BACKGROUND]
        )
        args = [*source_args, "-vf", frame, "-ss", "1", "-frames:v", "1", "-y", OUTPUT_FILE]
        self._runner.run(args, cwd=self._workdir)
        return (self._workdir / OUTPUT_FILE).read_bytes()

    def _subtitle_filter(self) -> str:
        """Relative paths avoid escaping a Windows drive letter inside the filtergraph."""
        if self._fonts_dir is None or not self._fonts_dir.is_dir():
            return f"ass={CAPTIONS_FILE}"
        target = self._workdir / FONTS_SUBDIR
        target.mkdir(exist_ok=True)
        for font in (*self._fonts_dir.glob("*.ttf"), *self._fonts_dir.glob("*.otf")):
            shutil.copy2(font, target / font.name)
        return f"ass={CAPTIONS_FILE}:fontsdir={FONTS_SUBDIR}"


def _sample_ass(settings: AppSettings) -> str:
    words = [Word(text, 0.5 + i * 0.25, 0.75 + i * 0.25) for i, text in enumerate(SAMPLE_LINE)]
    credit = settings.render.credit_template.replace("{streamer}", SAMPLE_STREAMER)
    overlay = Overlay(SAMPLE_HOOK, max(settings.render.hook_s, 2.0), credit, duration_s=3.0)
    return build_ass(words, caption_style(settings), overlay)
