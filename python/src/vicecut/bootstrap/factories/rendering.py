"""The clip renderer built from the settings: layout, captions, and the fastest working encoder."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from vicecut.adapters.http import HttpClient
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.scene import VisionSceneInspector
from vicecut.adapters.media.cutter import FfmpegCutter
from vicecut.adapters.media.encoders import (
    EncoderChain,
    VideoEncoder,
    gpu_encoding_works,
    nvenc,
    x264,
)
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.preview import caption_style
from vicecut.adapters.media.renderer import FfmpegClipRenderer
from vicecut.adapters.media.renderer import RenderSettings as RendererSettings
from vicecut.adapters.media.vi_words import IdentityGrouper, PyviWordGrouper, WordGrouper
from vicecut.adapters.media.webcam import OverlayWebcamFinder
from vicecut.application.screen_checks import ScreenTools
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.models import LayoutKind


def clip_renderer(s: AppSettings, ffmpeg: FfmpegRunner, fonts_dir: str) -> FfmpegClipRenderer:
    r = s.render
    style = caption_style(s)
    forced = None if r.layout == "auto" else LayoutKind(r.layout)
    fonts = Path(fonts_dir) if fonts_dir else None
    settings = RendererSettings(
        style, forced, r.hook_s, r.hook_max_s, r.hook_chars_per_s, r.max_duration_s, r.crf,
        r.preset, fonts_dir=fonts,
    )  # fmt: skip
    fallback = x264(r.preset, r.crf)
    preferred = nvenc(r.crf) if gpu_encoding_works(ffmpeg) else fallback
    return FfmpegClipRenderer(
        ffmpeg,
        settings,
        _grouper(s),
        _ENCODERS.chain(preferred, fallback),
    )


def screen_tools(s: AppSettings, http: HttpClient, llm: LlmSettings) -> ScreenTools:
    """The webcam search, and the picture check when a vision model is set (and the AI is on)."""
    webcams = OverlayWebcamFinder()
    if not s.ai.vision_model or s.ai.judge_provider != "llm":
        return ScreenTools(webcams)
    vision = dataclasses.replace(llm, model=s.ai.vision_model)
    return ScreenTools(webcams, VisionSceneInspector(http, vision))


def clip_cutter(ffmpeg: FfmpegRunner) -> FfmpegCutter:
    """Cuts the analysis clips; with the GPU encoder when it works."""
    return FfmpegCutter(ffmpeg, cut_encoders(ffmpeg))


def cut_encoders(ffmpeg: FfmpegRunner) -> EncoderChain:
    """For intermediate cuts (regions, clips before rendering): fast and nearly lossless."""
    fallback = x264("veryfast", 18)
    preferred = nvenc(18) if gpu_encoding_works(ffmpeg) else fallback
    return _ENCODERS.chain(preferred, fallback)


class _Encoders:
    """One chain per encoder pair for the whole process, so a failed NVENC stays switched off when
    the pipeline is rebuilt after a settings change."""

    def __init__(self) -> None:
        self._chains: dict[tuple[VideoEncoder, VideoEncoder], EncoderChain] = {}

    def chain(self, preferred: VideoEncoder, fallback: VideoEncoder) -> EncoderChain:
        return self._chains.setdefault((preferred, fallback), EncoderChain(preferred, fallback))


_ENCODERS = _Encoders()


def _grouper(s: AppSettings) -> WordGrouper:
    """Vietnamese subtitles are segmented into words so compounds stay together."""
    if s.ai.language == "vi" and s.render.word_grouping:
        return PyviWordGrouper()
    return IdentityGrouper()
