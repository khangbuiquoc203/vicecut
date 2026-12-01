"""Whisper (+ optional ensemble and Demucs voice isolation) built from the current settings.

Loading a model is slow, so the transcriber is rebuilt only when the transcription settings
change; the first clip after such a change is slower (the new model loads lazily, under a lock).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.gpu_fault import GpuFault
from vicecut.adapters.media.transcriber import (
    EnsembleTranscriber,
    FasterWhisperTranscriber,
    NullTranscriber,
    VocalIsolatingTranscriber,
    WhisperSettings,
)
from vicecut.adapters.media.vocals import DemucsVocalSeparator, SeparatorSettings
from vicecut.application.ports import SettingsProvider, Transcriber
from vicecut.application.settings_runtime import Rebuilt
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.models import Transcript
from vicecut.domain.settings_sections import AiSettings


def transcription_key(s: AppSettings) -> tuple[object, ...]:
    a = s.ai
    return (
        a.transcribe_enabled, a.whisper_model, a.whisper_device, a.whisper_compute_type,
        a.language, a.vocabulary, a.secondary_models, a.vocal_isolation,
    )  # fmt: skip


@dataclass(frozen=True, slots=True)
class _Built:
    full: Transcriber  # ensemble, voice isolation: what a published clip deserves
    quick: Transcriber  # the primary model alone (the same loaded model): good enough to choose


class SettingsTranscriber:
    def __init__(self, provider: SettingsProvider, ffmpeg: FfmpegRunner, separator: str) -> None:
        self._ffmpeg = ffmpeg
        self._separator = separator
        self._gpu = GpuFault()  # outlives a rebuild: a CUDA failure lasts as long as the process
        self._bound = Rebuilt(provider, transcription_key, lambda s: self._build(s.ai))

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        return self._bound.get().full.transcribe(media, hint)

    def quick(self) -> Transcriber:
        """One pass of the primary model, without ensemble or voice isolation: for deciding
        which regions are worth a clip. Shares the loaded model with ``transcribe``."""
        return _Quick(self._bound)

    def _build(self, ai: AiSettings) -> _Built:
        if not ai.transcribe_enabled:
            nothing = NullTranscriber(ai.language)
            return _Built(nothing, nothing)
        primary = _whisper(ai, ai.whisper_model, self._gpu)
        main: Transcriber = primary
        others: list[Transcriber] = [_whisper(ai, name, self._gpu) for name in ai.secondary_models]
        if ai.vocal_isolation != "off":
            device = "cpu" if ai.whisper_device == "cpu" else "cuda"
            separator = DemucsVocalSeparator(
                self._ffmpeg, SeparatorSettings(self._separator, device)
            )
            on_voice = VocalIsolatingTranscriber(primary, separator)  # same loaded model
            if ai.vocal_isolation == "primary":
                main = on_voice
            else:
                others.insert(0, on_voice)
        return _Built(EnsembleTranscriber(main, others) if others else main, primary)


class _Quick:
    def __init__(self, bound: Rebuilt[_Built]) -> None:
        self._bound = bound

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        return self._bound.get().quick.transcribe(media, hint)


def _whisper(ai: AiSettings, model: str, gpu: GpuFault) -> FasterWhisperTranscriber:
    settings = WhisperSettings(
        model, ai.whisper_device, ai.whisper_compute_type, ai.language, vocabulary=ai.vocabulary
    )
    return FasterWhisperTranscriber(settings, gpu)
