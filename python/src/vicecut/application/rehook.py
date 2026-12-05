"""Use case: write a new hook for a clip that is not published yet, and re-render it."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from vicecut.application.ports import (
    ClipRenderer,
    ClipSummary,
    HookContext,
    HookContextStore,
    HookRequest,
    HookWriter,
    MomentStore,
)
from vicecut.application.produce import render_with_hook, subtitle_context
from vicecut.application.progress import HOOK, RENDERING, current_progress
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.domain.errors import DomainError, NotFoundError
from vicecut.domain.hooks import HookDecision
from vicecut.domain.models import Channel, LiveStream
from vicecut.domain.profanity import ProfanityFilter

log = logging.getLogger(__name__)
SOURCE_FILE = "source.mp4"


@dataclass(frozen=True, slots=True)
class RebuildSettings:
    work_root: Path
    credit_template: str
    post_roll_s: float  # the spike sits post_roll_s before the end of the clip window
    default_spike_offset_s: float  # when the moment record is gone (= pre_roll_s)


class HookContextRebuilder:
    """For clips made before contexts were saved: transcribe the kept footage again. Chat is
    not stored, so the rebuilt context has none."""

    def __init__(
        self, subtitles: SubtitlePipeline, contexts: HookContextStore, settings: RebuildSettings
    ) -> None:
        self._subtitles = subtitles
        self._contexts = contexts
        self._settings = settings

    def rebuild(self, summary: ClipSummary) -> HookContext:
        source = self._settings.work_root / summary.moment_id / SOURCE_FILE
        if not source.exists():
            raise NotFoundError(f"no footage kept for clip {summary.moment_id}")
        channel = Channel("", "", summary.channel_name or "streamer")
        stream = LiveStream(summary.video_id, channel, "", is_live=False)
        transcript = self._subtitles.run(source, subtitle_context(stream))
        request = HookRequest(stream, transcript, (), self._spike_offset(summary))
        credit = self._settings.credit_template.format(streamer=channel.name)
        context = HookContext(summary.moment_id, request, source, credit, summary.path)
        self._contexts.save(context)
        return context

    def _spike_offset(self, summary: ClipSummary) -> float:
        if summary.window is None:
            return self._settings.default_spike_offset_s
        return max(0.0, summary.window.duration - self._settings.post_roll_s)


@dataclass(frozen=True, slots=True)
class RehookDeps:
    contexts: HookContextStore
    hook_writer: HookWriter
    renderer: ClipRenderer
    store: MomentStore
    rebuilder: HookContextRebuilder


class RehookService:
    def __init__(self, deps: RehookDeps, profanity: ProfanityFilter | None) -> None:
        self._deps = deps
        self._profanity = profanity

    def pending(self) -> list[str]:
        """Clips that may still change: rendered but not published."""
        return [s.moment_id for s in self._deps.store.clip_summaries() if not s.published]

    def rehook(self, moment_id: str) -> HookDecision:
        summary = self._summary(moment_id)
        if summary.published:
            raise DomainError(f"clip {moment_id} is already published")
        progress = current_progress()
        progress.enter(HOOK, "Loading the clip's transcript and chat")
        context = self._context(summary)
        progress.update(detail="Asking the AI for a new hook")
        decision = self._deps.hook_writer.write(context.request)
        text = decision.chosen.text
        hook = self._profanity.mask_text(text) if self._profanity else text
        progress.note(f"New hook: {hook}")
        progress.complete(HOOK)
        progress.enter(RENDERING, "Rendering the clip with the new hook")
        render_with_hook(self._deps.renderer, context, hook)
        self._deps.store.update_clip_hook(moment_id, hook)
        log.info("rehooked %s: %r → %r", moment_id, summary.hook, hook)
        return decision

    def context_for(self, summary: ClipSummary) -> HookContext:
        """Saved context, rebuilt from the footage when missing (used by the evaluation)."""
        return self._context(summary)

    def _context(self, summary: ClipSummary) -> HookContext:
        try:
            return self._deps.contexts.load(summary.moment_id)
        except NotFoundError:
            return self._deps.rebuilder.rebuild(summary)

    def _summary(self, moment_id: str) -> ClipSummary:
        for summary in self._deps.store.clip_summaries():
            if summary.moment_id == moment_id:
                return summary
        raise NotFoundError(f"no clip {moment_id}")
