"""The speech source's adapters, built from the current settings at each scan (ADR 0012): the model,
the device and the language model can change in Settings without a restart."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.speech_judge import LlmSpeechJudge
from vicecut.adapters.media.speech_skim import WhisperSpeechSkimmer, skim_settings
from vicecut.application.moment_sources import MomentSource
from vicecut.application.ports import SettingsProvider
from vicecut.application.speech_source import SpeechSource
from vicecut.application.use_cases.secrets import SecretService
from vicecut.bootstrap.factories.pipeline import BASE_ALLOWED_HOSTS
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import Transcript
from vicecut.domain.settings_changes import SecretName
from vicecut.domain.speech_moments import SpeechPick
from vicecut.domain.video import VideoMetadata

SPEECH_ANSWER_LENGTH = 400  # four line numbers, scores and short reasons
SPEECH_TEMPERATURE = 0.2


@dataclasses.dataclass(frozen=True, slots=True)
class SpeechInfra:
    settings: SettingsProvider
    secrets: SecretService
    work_root: Path
    cookies: Callable[[], Mapping[str, Any]]


class _SettingsSkimmer:
    def __init__(self, infra: SpeechInfra) -> None:
        self._infra = infra

    def skim(self, video: VideoMetadata) -> Transcript:
        ai = self._infra.settings.current().ai
        if ai.judge_provider != "llm" or not ai.transcribe_enabled:
            raise ExternalServiceError("reading the speech needs transcription and the AI judge")
        model = self._infra.settings.current().moments.speech_model
        settings = skim_settings(model, ai.whisper_device, ai.whisper_compute_type, ai.language)
        skimmer = WhisperSpeechSkimmer(settings, self._infra.work_root, self._infra.cookies)
        return skimmer.skim(video)


class _SettingsJudge:
    def __init__(self, infra: SpeechInfra) -> None:
        self._infra = infra

    def pick(self, lines: Sequence[str], title: str) -> list[SpeechPick]:
        ai = self._infra.settings.current().ai
        host = urlparse(ai.llm_base_url).hostname or "localhost"
        http = UrllibHttpClient(BASE_ALLOWED_HOSTS | {host})
        key = self._infra.secrets.value(SecretName.LLM_API_KEY)
        llm = LlmSettings(ai.llm_base_url, ai.llm_model, key, ai.llm_timeout_s)
        tuned = dataclasses.replace(
            llm, max_tokens=SPEECH_ANSWER_LENGTH, temperature=SPEECH_TEMPERATURE
        )
        return LlmSpeechJudge(http, tuned).pick(lines, title)


def speech_source(infra: SpeechInfra) -> MomentSource:
    def workers() -> int:
        return infra.settings.current().ai.llm_parallel

    return SpeechSource(_SettingsSkimmer(infra), _SettingsJudge(infra), workers)
