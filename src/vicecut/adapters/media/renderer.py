"""Renders a 1080x1920 clip: layout + word-highlighted captions + hook + loudness normalisation."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from vicecut.adapters.media.ass import CaptionStyle, Overlay, build_ass
from vicecut.adapters.media.encoders import EncoderChain, VideoEncoder, x264
from vicecut.adapters.media.ffmpeg import FfmpegRunner, MediaInfo
from vicecut.adapters.media.layouts import (
    OUT_H,
    OUT_W,
    Cam,
    FrameSize,
    Rect,
    caption_top,
    choose_layout,
    filtergraph,
    hook_center_y,
)
from vicecut.adapters.media.vi_words import IdentityGrouper, WordGrouper
from vicecut.application.ports import RenderRequest, RenderResult
from vicecut.domain.errors import RenderError
from vicecut.domain.hooks import hook_display_seconds
from vicecut.domain.models import LayoutKind
from vicecut.domain.screen import ScreenArea, Webcam

CAPTIONS_FILE = "captions.ass"
# The clips are 30 fps: frames beyond that are dropped before the filters, not after them
# (a 60 fps source rendered in half the time, measured).
OUT_FPS = 30
FONTS_SUBDIR = "fonts"


@dataclass(frozen=True, slots=True)
class RenderSettings:
    caption_style: CaptionStyle = field(default_factory=CaptionStyle)
    forced_layout: LayoutKind | None = None
    hook_s: float = 2.5  # minimum time the hook stays up; longer hooks get more (≤ hook_max_s)
    hook_max_s: float = 4.0
    hook_chars_per_s: float = 15.0
    max_duration_s: float = 60.0
    crf: int = 20
    preset: str = "veryfast"
    target_lufs: float = -14.0
    fonts_dir: Path | None = None  # bundled fonts (e.g. Be Vietnam Pro), no system install


class FfmpegClipRenderer:
    def __init__(
        self,
        runner: FfmpegRunner,
        settings: RenderSettings,
        grouper: WordGrouper | None = None,
        encoders: EncoderChain | None = None,
    ) -> None:
        self._runner = runner
        self._settings = settings
        self._grouper: WordGrouper = grouper or IdentityGrouper()
        fallback = x264(settings.preset, settings.crf)
        self._encoders = encoders or EncoderChain(fallback, fallback)

    def render(self, request: RenderRequest) -> RenderResult:
        info = self._runner.probe(request.source)
        frame = FrameSize(info.width, info.height)
        cam = _cam(request.webcam, frame)
        layout = choose_layout(cam, self._settings.forced_layout)
        duration = min(info.duration_s, self._settings.max_duration_s)
        workdir = request.output.parent / f".work-{request.moment_id}"
        workdir.mkdir(parents=True, exist_ok=True)
        settings = self._settings
        hook_s = hook_display_seconds(
            request.hook, settings.hook_s, settings.hook_chars_per_s, settings.hook_max_s
        )
        overlay = Overlay(
            request.hook,
            hook_s,
            request.credit,
            duration,
            hook_y=hook_center_y(layout, frame),
            caption_top=caption_top(layout, frame),
        )
        transcript = request.transcript
        lines = [self._grouper.group(line) for line in transcript.lines]
        words = () if lines else self._grouper.group(transcript.words)
        ass = build_ass(words, self._settings.caption_style, overlay, lines=lines)
        (workdir / CAPTIONS_FILE).write_text(ass, encoding="utf-8")
        graph = (
            f"[0:v]fps={OUT_FPS}[in];{filtergraph(layout, frame, cam)};"
            f"[v]{self._subtitle_filter(workdir)}[vout]"
        )
        self._encoders.encode(
            lambda encoder: self._runner.run(
                self._ffmpeg_args(request, (graph, encoder), duration, info),
                cwd=workdir,
                expected_s=duration,
            )
        )
        return RenderResult(request.output, self._verify(request.output), layout)

    def _subtitle_filter(self, workdir: Path) -> str:
        """libass filter; bundled fonts are copied next to the captions (relative path avoids
        escaping a Windows drive letter inside the filtergraph)."""
        fonts = self._settings.fonts_dir
        if fonts is None or not fonts.is_dir():
            return f"ass={CAPTIONS_FILE}"
        target = workdir / FONTS_SUBDIR
        target.mkdir(exist_ok=True)
        for font in (*fonts.glob("*.ttf"), *fonts.glob("*.otf")):
            shutil.copy2(font, target / font.name)
        return f"ass={CAPTIONS_FILE}:fontsdir={FONTS_SUBDIR}"

    def _ffmpeg_args(
        self,
        request: RenderRequest,
        how: tuple[str, VideoEncoder],
        duration: float,
        info: MediaInfo,
    ) -> list[str]:
        graph, encoder = how
        video = [
            "-i",
            str(request.source.resolve()),
            "-t",
            f"{duration:.3f}",
            "-filter_complex",
            graph,
            "-map",
            "[vout]",
            *encoder.args,
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(OUT_FPS),
        ]
        audio = (
            [
                "-map",
                "0:a:0",
                "-af",
                f"loudnorm=I={self._settings.target_lufs}:TP=-1.5:LRA=11",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ar",
                "44100",
            ]
            if info.has_audio
            else ["-an"]
        )
        return [*video, *audio, "-movflags", "+faststart", str(request.output.resolve())]

    def _verify(self, output: Path) -> float:
        result = self._runner.probe(output)
        if (result.width, result.height) != (OUT_W, OUT_H) or result.duration_s < 1.0:
            raise RenderError(
                f"bad render {output}: {result.width}x{result.height}, {result.duration_s:.1f}s"
            )
        return result.duration_s


def _cam(webcam: Webcam | None, frame: FrameSize) -> Cam | None:
    """The webcam (found as shares of the frame) in this footage's pixels."""
    if webcam is None:
        return None
    size = (frame.width, frame.height)
    return Cam(_rect(webcam.box, size), _rect(webcam.face, size))


def _rect(area: ScreenArea, size: tuple[int, int]) -> Rect:
    return Rect(*area.pixels(size))
