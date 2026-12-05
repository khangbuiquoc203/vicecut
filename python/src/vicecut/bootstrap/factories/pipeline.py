"""The clip pipeline (transcribe → judge → hook → render) built from the current settings.

``ClipPipeline`` is what the runner, the VOD scanner and the rehook job call: each call uses a
``ClipProducer`` / ``RehookService`` built from the settings of that moment (ADR 0004). Whisper
models are reloaded only when the transcription settings themselves change.
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.judge import OpenAICompatibleJudge
from vicecut.adapters.llm.subtitle_editor import (
    NullSubtitleEditor,
)
from vicecut.adapters.llm.trimmer import OpenAICompatibleTrimmer
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.renderer import FfmpegClipRenderer
from vicecut.adapters.storage.hook_context import JsonHookContextStore
from vicecut.adapters.storage.sqlite import SqliteStore
from vicecut.application.judging import FallbackJudge, HeuristicJudge
from vicecut.application.ports import (
    FootageSource,
    HookWriter,
    MomentJudge,
    SettingsProvider,
    SubtitleEditor,
)
from vicecut.application.ports.moments import (
    ClipTrimmer,
    PreparedClip,
    QualityFootage,
    RegionContext,
    TrimmedClip,
)
from vicecut.application.produce import ProducerDeps, ProducerSettings
from vicecut.application.produce_kept import KeptClipProducer
from vicecut.application.produce_region import RegionTools
from vicecut.application.rehook import (
    HookContextRebuilder,
    RebuildSettings,
    RehookDeps,
    RehookService,
)
from vicecut.application.screen_checks import ScreenTools
from vicecut.application.settings_runtime import Rebuilt
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.application.use_cases.secrets import SecretService
from vicecut.bootstrap.factories.rendering import clip_cutter, clip_renderer, screen_tools
from vicecut.bootstrap.factories.transcription import SettingsTranscriber
from vicecut.bootstrap.factories.writers import hook_policy, llm_hook_writer, llm_subtitle_editor
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.hooks import HookDecision
from vicecut.domain.models import MomentCandidate, ProducedClip, Transcript
from vicecut.domain.profanity import ProfanityFilter
from vicecut.domain.screen import Webcam
from vicecut.domain.settings_changes import SecretName

log = logging.getLogger(__name__)
JUDGE_MAX_TOKENS = 800  # a verdict is a score, a caption and a few hashtags
TRIM_MAX_TOKENS = 400  # two numbers and a reason
BASE_ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1", ".tiktokapis.com", "api.telegram.org"})


@dataclass(frozen=True, slots=True)
class PipelineInfra:
    """What the pipeline needs besides settings (from config.toml and the container)."""

    data_dir: Path
    ffmpeg: FfmpegRunner
    store: SqliteStore
    hook_contexts: JsonHookContextStore
    footage: FootageSource
    secrets: SecretService
    fonts_dir: str = ""
    prompt_dir: str = ""
    separator_model: str = "htdemucs_ft"
    quality: QualityFootage | None = None  # past videos: footage at a chosen height


class ClipPipeline:
    """A ``MomentProducer`` and ``Rehooker`` that follows the settings."""

    def __init__(self, provider: SettingsProvider, infra: PipelineInfra) -> None:
        self._infra = infra
        self.transcriber = SettingsTranscriber(provider, infra.ffmpeg, infra.separator_model)
        self._producer = Rebuilt(provider, lambda s: (s.ai, s.render), self._build_producer)
        self._rehook = Rebuilt(provider, _rehook_key, self._build_rehook)
        self._hooks = Rebuilt(provider, lambda s: s.ai, lambda s: _parts(s, infra).hook_writer)

    def produce(self, candidate: MomentCandidate) -> ProducedClip | None:
        return self._producer.get().produce(candidate)

    def start_region(self, candidate: MomentCandidate) -> bool:
        return self._producer.get().start_region(candidate)

    def download_region(self, candidate: MomentCandidate, context: RegionContext) -> Path:
        return self._producer.get().download_region(candidate, context)

    def fail_region(self, candidate: MomentCandidate, error: ExternalServiceError) -> None:
        self._producer.get().fail_region(candidate, error)

    def prepare_region(
        self, candidate: MomentCandidate, context: RegionContext, footage: Path
    ) -> TrimmedClip | None:
        return self._producer.get().prepare_region(candidate, context, footage)

    def rate_region(self, trimmed: TrimmedClip, candidate: MomentCandidate) -> PreparedClip | None:
        return self._producer.get().rate_region(trimmed, candidate)

    def find_webcam(self, rated: Sequence[PreparedClip]) -> Webcam | None:
        return self._producer.get().find_webcam(rated)

    def check_picture(self, prepared: PreparedClip) -> PreparedClip | None:
        return self._producer.get().check_picture(prepared)

    def release_picture_model(self) -> None:
        self._producer.get().release_picture_model()

    def sharpen(self, prepared: PreparedClip) -> PreparedClip:
        return self._producer.get().sharpen(prepared)

    def transcribe_final(self, prepared: PreparedClip) -> PreparedClip:
        return self._producer.get().transcribe_final(prepared)

    def review_subtitles(self, prepared: PreparedClip) -> PreparedClip:
        return self._producer.get().review_subtitles(prepared)

    def write_hook(self, prepared: PreparedClip) -> PreparedClip:
        return self._producer.get().write_hook(prepared)

    def render_prepared(self, prepared: PreparedClip) -> ProducedClip:
        return self._producer.get().render_prepared(prepared)

    def discard(self, prepared: PreparedClip, reason: str) -> None:
        self._producer.get().discard(prepared, reason)

    def rehook(self, moment_id: str) -> HookDecision:
        return self._rehook.get().rehook(moment_id)

    def rehook_service(self) -> RehookService:
        return self._rehook.get()

    def hook_writer(self) -> HookWriter:
        return self._hooks.get()

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        return self.transcriber.transcribe(media, hint)

    def _subtitles(self, s: AppSettings, editor: SubtitleEditor) -> SubtitlePipeline:
        return SubtitlePipeline(self.transcriber, editor, _profanity(s))

    def _build_producer(self, s: AppSettings) -> KeptClipProducer:
        log.info(
            "clip pipeline built from settings v%d (min viral score %d, model %s)",
            s.version, s.ai.min_viral_score, s.ai.llm_model,
        )  # fmt: skip
        infra, parts = self._infra, _parts(s, self._infra)
        deps = ProducerDeps(
            infra.footage,
            self._subtitles(s, parts.subtitle_editor),
            parts.judge,
            parts.hook_writer,
            parts.renderer,
            infra.store,
            infra.hook_contexts,
            parts.screen,
        )
        settings = ProducerSettings(
            work_root=infra.data_dir / "work",
            clips_dir=infra.data_dir / "clips",
            min_viral_score=s.ai.min_viral_score,
            credit_template=s.render.credit_template,
            censor_profanity=s.ai.subtitle_censor,
            extra_profanity=s.ai.subtitle_extra_profanity,
        )
        tools = RegionTools(
            parts.trimmer,
            clip_cutter(infra.ffmpeg),
            infra.quality,
            SubtitlePipeline(self.transcriber.quick(), NullSubtitleEditor(), _profanity(s)),
        )
        return KeptClipProducer(deps, settings, tools)

    def _build_rehook(self, s: AppSettings) -> RehookService:
        infra, parts = self._infra, _parts(s, self._infra)
        rebuild = RebuildSettings(
            infra.data_dir / "work",
            s.render.credit_template,
            s.detection.post_roll_s,
            s.detection.pre_roll_s,
        )
        subtitles = self._subtitles(s, parts.subtitle_editor)
        rebuilder = HookContextRebuilder(subtitles, infra.hook_contexts, rebuild)
        deps = RehookDeps(
            infra.hook_contexts, parts.hook_writer, parts.renderer, infra.store, rebuilder
        )
        return RehookService(deps, _profanity(s))


def _rehook_key(s: AppSettings) -> object:
    return (s.ai, s.render, s.detection.pre_roll_s, s.detection.post_roll_s)


@dataclass(frozen=True, slots=True)
class _Parts:
    judge: MomentJudge
    hook_writer: HookWriter
    subtitle_editor: SubtitleEditor
    renderer: FfmpegClipRenderer
    trimmer: ClipTrimmer | None
    screen: ScreenTools


def _parts(s: AppSettings, infra: PipelineInfra) -> _Parts:
    host = urlparse(s.ai.llm_base_url).hostname or "localhost"
    http = UrllibHttpClient(BASE_ALLOWED_HOSTS | {host})  # the LLM host the user configured
    api_key = infra.secrets.value(SecretName.LLM_API_KEY)
    llm = LlmSettings(s.ai.llm_base_url, s.ai.llm_model, api_key, s.ai.llm_timeout_s)
    policy = hook_policy(s)
    use_llm = s.ai.judge_provider == "llm"
    heuristic = HeuristicJudge()
    judge: MomentJudge = (
        FallbackJudge(
            OpenAICompatibleJudge(http, dataclasses.replace(llm, max_tokens=JUDGE_MAX_TOKENS)),
            heuristic,
        )
        if use_llm
        else heuristic
    )
    return _Parts(
        judge=judge,
        hook_writer=llm_hook_writer(s, (http, llm, policy), infra.prompt_dir),
        subtitle_editor=llm_subtitle_editor(s, http, llm) if use_llm else NullSubtitleEditor(),
        renderer=clip_renderer(s, infra.ffmpeg, infra.fonts_dir),
        trimmer=OpenAICompatibleTrimmer(http, dataclasses.replace(llm, max_tokens=TRIM_MAX_TOKENS))
        if use_llm
        else None,
        screen=screen_tools(s, http, llm),
    )


def _profanity(s: AppSettings) -> ProfanityFilter | None:
    return ProfanityFilter(s.ai.subtitle_extra_profanity) if s.ai.subtitle_censor else None
