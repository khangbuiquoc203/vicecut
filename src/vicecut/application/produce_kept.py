"""The last steps of a past video's scan, for the clips kept among the rated regions.

``ClipFinisher`` runs each step for every kept clip before the next one starts, so the AI model a
step needs (the vision model, Whisper, the language model) is loaded once instead of once a clip.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from vicecut.application.ports import HookContext
from vicecut.application.ports.moments import PreparedClip
from vicecut.application.produce import render_with_hook, subtitle_context
from vicecut.application.produce_region import RegionClipProducer
from vicecut.application.progress import RENDERING, current_progress
from vicecut.application.region_timing import trimmed as _trimmed
from vicecut.application.screen_checks import Look, other_game_reason
from vicecut.application.step_times import timed
from vicecut.domain.models import MomentStatus, ProducedClip
from vicecut.domain.progress import ItemStatus
from vicecut.domain.screen import Webcam


class KeptClipProducer(RegionClipProducer):
    def find_webcam(self, rated: Sequence[PreparedClip]) -> Webcam | None:
        """The video's webcam, from the footage of every rated clip (moments far apart)."""
        with timed("webcam search"):
            return self._deps.screen.webcams.find([p.source for p in rated])

    def check_picture(self, prepared: PreparedClip) -> PreparedClip | None:
        """The clip with what its picture shows and how much happens on it, or ``None`` (and
        dropped) when it is another game: a streamer can switch games in the middle of a stream."""
        with timed("picture check"):
            report = self._deps.screen.look(prepared.source, current_progress())
        if report.shows_other_game:
            self.discard(prepared, other_game_reason(report))
            return None
        return replace(prepared, scene=report.description, action=report.action)

    def release_picture_model(self) -> None:
        """After the picture checks: the vision model leaves the GPU before Whisper runs (with
        both loaded, the full transcription ran out of GPU memory, 2026-11-28)."""
        self._deps.screen.release()

    def transcribe_final(self, prepared: PreparedClip) -> PreparedClip:
        """Speech recognition of the clip itself with the full transcriber (no language model)."""
        if self._tools.analysis is None:
            return prepared  # the region was transcribed in full already
        context = subtitle_context(prepared.candidate.stream)
        with timed("full transcription"):
            transcript = self._deps.subtitles.transcribe(prepared.source, context)
        return replace(prepared, transcript=transcript)

    def review_subtitles(self, prepared: PreparedClip) -> PreparedClip:
        """The AI review and masking of the final transcript."""
        if self._tools.analysis is None:
            return prepared
        context = subtitle_context(prepared.candidate.stream)
        with timed("AI subtitle review"):
            transcript = self._deps.subtitles.finish(prepared.transcript, context)
        return replace(prepared, transcript=transcript)

    def write_hook(self, prepared: PreparedClip) -> PreparedClip:
        context = self._kept_context(prepared)
        self._save_context(context)
        with timed("AI hook"):
            hook = self._hook(context.request)
        return replace(prepared, verdict=replace(prepared.verdict, hook=hook))

    def render_prepared(self, prepared: PreparedClip) -> ProducedClip:
        """Encode the clip with its hook (written by ``write_hook``) and record it."""
        progress = current_progress()
        context = self._kept_context(prepared)
        verdict = prepared.verdict
        progress.enter(RENDERING, "Rendering the vertical clip")
        with timed("encode"):
            clip = render_with_hook(self._deps.renderer, context, verdict.hook)
        progress.item_done(RENDERING)
        self._deps.store.save_clip(clip, verdict)
        self._deps.store.mark_moment(prepared.candidate.id, MomentStatus.RENDERED)
        progress.item(prepared.candidate.id, ItemStatus.DONE)
        progress.note(f"Clip rendered ({clip.duration_s:.0f} s): {verdict.hook}")
        return ProducedClip(candidate=prepared.candidate, clip=clip, verdict=verdict)

    def sharpen(self, prepared: PreparedClip) -> PreparedClip:
        """The kept clip in full quality: only its own seconds are downloaded again. Thread-safe."""
        with timed("full-quality download"):
            sharp = self._media.sharp_clip(
                prepared.candidate, prepared.trim, prepared.analysis_height
            )
        if sharp is None:
            return prepared
        current_progress().note(
            f"Downloaded the clip in full quality ({sharp.stat().st_size / 1e6:.1f} MB)"
        )
        prepared.source.unlink(missing_ok=True)
        return replace(prepared, source=sharp)

    def _kept_context(self, prepared: PreparedClip) -> HookContext:
        look = Look(prepared.scene, prepared.webcam)
        return self._hook_context(_trimmed(prepared), prepared.source, prepared.transcript, look)
