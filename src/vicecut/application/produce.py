"""Use case: turn a moment candidate into a rendered 9:16 clip (or reject it)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, replace
from pathlib import Path

from vicecut.application.ports import (
    ClipRenderer,
    FootageSource,
    HookContext,
    HookContextStore,
    HookRequest,
    HookWriter,
    JudgeInput,
    MomentJudge,
    MomentStore,
    RenderRequest,
)
from vicecut.application.progress import (
    DOWNLOADING,
    PER_CLIP_STAGES,
    RATING,
    RENDERING,
    TRANSCRIBING,
    ProgressSink,
    current_progress,
    video_time,
)
from vicecut.application.screen_checks import Look, ScreenTools, other_game_reason
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.domain.audience_evidence import audience_evidence
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import (
    LiveStream,
    MomentCandidate,
    MomentStatus,
    ProducedClip,
    RenderedClip,
    Transcript,
    Verdict,
)
from vicecut.domain.profanity import ProfanityFilter
from vicecut.domain.progress import ItemStatus

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ProducerSettings:
    work_root: Path
    clips_dir: Path
    min_viral_score: int = 6
    credit_template: str = "{streamer}"
    censor_profanity: bool = True
    extra_profanity: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProducerDeps:
    footage: FootageSource
    subtitles: SubtitlePipeline
    judge: MomentJudge
    hook_writer: HookWriter
    renderer: ClipRenderer
    store: MomentStore
    contexts: HookContextStore
    screen: ScreenTools = field(default_factory=ScreenTools)


class ClipProducer:
    """Fetch footage → subtitles → judge → (if good enough) hook → render.

    The hook is written only for moments that pass the score, so rejected clips cost no
    hook-writing calls. Every outcome is recorded in the store.
    """

    def __init__(self, deps: ProducerDeps, settings: ProducerSettings) -> None:
        self._deps = deps
        self._settings = settings
        self._profanity = (
            ProfanityFilter(settings.extra_profanity) if settings.censor_profanity else None
        )

    def produce(self, candidate: MomentCandidate) -> ProducedClip | None:
        store = self._deps.store
        progress = current_progress()
        if store.has_overlapping_moment(candidate.stream.video_id, candidate.window):
            log.info("skip duplicate moment %s", candidate.id)
            reason = "Overlaps a moment that was already processed"
            progress.item(candidate.id, ItemStatus.SKIPPED, reason=reason)
            progress.note(f"Moment {video_time(candidate.window.start)} skipped: {reason.lower()}")
            self._pass_stages(progress)
            return None
        store.save_moment(candidate)
        progress.item(candidate.id, ItemStatus.RUNNING)
        try:
            return self._produce(candidate)
        except ExternalServiceError as exc:
            log.warning("moment %s failed: %s", candidate.id, exc)
            store.mark_moment(candidate.id, MomentStatus.FAILED, str(exc)[:500])
            progress.item(candidate.id, ItemStatus.FAILED, reason=str(exc)[:200])
            progress.note(f"Moment {video_time(candidate.window.start)} failed: {str(exc)[:200]}")
            return None

    def _pass_stages(self, progress: ProgressSink) -> None:
        """A skipped moment still counts as handled, so the stage counters stay honest."""
        for stage in PER_CLIP_STAGES:
            progress.item_done(stage)

    def _produce(self, candidate: MomentCandidate) -> ProducedClip | None:
        workdir = self._settings.work_root / candidate.id
        workdir.mkdir(parents=True, exist_ok=True)
        progress = current_progress()
        source = self._fetch(candidate, workdir, progress)
        transcript = self._transcribe(candidate, source, progress)
        verdict = self._rate(candidate, transcript, progress)
        if not verdict.is_publishable(self._settings.min_viral_score):
            self._reject_moment(candidate, f"score {verdict.viral_score}: {verdict.reason}")
            return None
        report = self._deps.screen.look(source, progress)
        self._deps.screen.release()  # Whisper needs the GPU for the next moment
        if report.shows_other_game:
            self._reject_moment(candidate, other_game_reason(report))
            return None
        look = Look(report.description, self._deps.screen.webcams.find([source]))
        context = self._hook_context(candidate, source, transcript, look)
        verdict = replace(verdict, hook=self._hook(context.request))
        self._save_context(context)
        progress.enter(RENDERING, "Rendering the vertical clip")
        clip = render_with_hook(self._deps.renderer, context, verdict.hook)
        progress.item_done(RENDERING)
        self._deps.store.save_clip(clip, verdict)
        self._deps.store.mark_moment(candidate.id, MomentStatus.RENDERED)
        progress.item(candidate.id, ItemStatus.DONE)
        progress.note(f"Clip rendered ({clip.duration_s:.0f} s): {verdict.hook}")
        return ProducedClip(candidate=candidate, clip=clip, verdict=verdict)

    def _reject_moment(self, candidate: MomentCandidate, reason: str) -> None:
        progress = current_progress()
        self._deps.store.mark_moment(candidate.id, MomentStatus.REJECTED, reason[:500])
        progress.item(candidate.id, ItemStatus.REJECTED, reason=reason[:200])
        progress.note(f"Moment {video_time(candidate.window.start)} rejected by AI: {reason}")

    def _fetch(self, candidate: MomentCandidate, workdir: Path, progress: ProgressSink) -> Path:
        window = candidate.window
        span = f"{video_time(window.start)}-{video_time(window.end)}"
        progress.enter(DOWNLOADING, f"Downloading the section {span}")
        progress.note(f"Downloading section {span}")
        source = self._deps.footage.fetch(candidate.stream, window, workdir)
        progress.note(f"Downloaded {source.stat().st_size / 1e6:.1f} MB")
        progress.item_done(DOWNLOADING)
        return source

    def _transcribe(
        self, candidate: MomentCandidate, source: Path, progress: ProgressSink
    ) -> Transcript:
        progress.enter(TRANSCRIBING, "Transcribing the speech")
        transcript = self._deps.subtitles.run(source, subtitle_context(candidate.stream))
        progress.item_done(TRANSCRIBING)
        return transcript

    def _rate(
        self, candidate: MomentCandidate, transcript: Transcript, progress: ProgressSink
    ) -> Verdict:
        progress.enter(RATING, "Asking the AI to rate the moment")
        judged = self._deps.judge.judge(_judge_input(candidate, transcript))
        progress.item_done(RATING)
        return self._mask_verdict(judged)

    def _hook(self, request: HookRequest) -> str:
        decision = self._deps.hook_writer.write(request)
        log.info("hook (%s): %r", decision.chosen.kind, decision.chosen.text)
        return self._mask(decision.chosen.text)

    def _hook_context(
        self, candidate: MomentCandidate, source: Path, transcript: Transcript, look: Look
    ) -> HookContext:
        request = HookRequest(
            candidate.stream,
            transcript,
            candidate.chat_lines,
            candidate.spike_offset_s,
            look.scene,
        )
        credit = self._settings.credit_template.format(streamer=candidate.stream.channel.name)
        output = self._settings.clips_dir / f"{candidate.id}.mp4"
        return HookContext(candidate.id, request, source, credit, output, look.webcam)

    def _save_context(self, context: HookContext) -> None:
        try:
            self._deps.contexts.save(context)
        except ExternalServiceError as exc:  # the clip is fine; only a later rehook is lost
            log.warning("hook context for %s not saved: %s", context.moment_id, exc)

    def _mask_verdict(self, verdict: Verdict) -> Verdict:
        return replace(verdict, caption=self._mask(verdict.caption))

    def _mask(self, text: str) -> str:
        return self._profanity.mask_text(text) if self._profanity else text


def subtitle_context(stream: LiveStream) -> str:
    return f"{stream.channel.name}. {stream.title}"


def render_with_hook(renderer: ClipRenderer, context: HookContext, hook: str) -> RenderedClip:
    request = RenderRequest(
        context.moment_id,
        context.source,
        context.request.transcript,
        hook,
        context.credit,
        context.output,
        context.webcam,
    )
    result = renderer.render(request)
    return RenderedClip(context.moment_id, result.path, result.duration_s, result.layout)


def _judge_input(candidate: MomentCandidate, transcript: Transcript) -> JudgeInput:
    evidence = audience_evidence(candidate.signals, candidate.viewer_comments)
    return JudgeInput(
        candidate.stream, transcript, candidate.chat_sample, candidate.chat_score, evidence
    )
