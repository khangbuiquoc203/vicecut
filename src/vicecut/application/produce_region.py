"""Turning a region of a past video into a clip: download the region, let the AI pick the exact
moment, cut it, rate it, and (for the best ones only) write the hook and render.

``ClipProducer`` (live and chat-detected moments) is unchanged; this subclass adds the region flow.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, replace
from pathlib import Path

from vicecut.application.ports.moments import (
    ClipTrimmer,
    MediaCutter,
    PreparedClip,
    QualityFootage,
    RegionContext,
    TrimmedClip,
)
from vicecut.application.produce import (
    ClipProducer,
    ProducerDeps,
    ProducerSettings,
    _judge_input,
    subtitle_context,
)
from vicecut.application.progress import (
    RATING,
    REGION_STAGES,
    TRANSCRIBING,
    TRIMMING,
    ProgressSink,
    current_progress,
    video_time,
)
from vicecut.application.region_media import RegionMedia
from vicecut.application.region_timing import label as _label
from vicecut.application.region_timing import shifted as _shifted
from vicecut.application.region_trim import choose_trim
from vicecut.application.step_times import timed
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.domain.clip_trim import slice_transcript
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import (
    MomentCandidate,
    MomentStatus,
    Transcript,
    Verdict,
)
from vicecut.domain.progress import ItemStatus

log = logging.getLogger(__name__)
CLIP_FILE = "clip.mp4"


@dataclass(frozen=True, slots=True)
class RegionTools:
    trimmer: ClipTrimmer | None
    cutter: MediaCutter
    quality: QualityFootage | None = None  # without it every region is fetched as it is
    # A cheaper transcription to choose regions with; the kept clips then get the full one.
    analysis: SubtitlePipeline | None = None


class RegionClipProducer(ClipProducer):
    def __init__(self, deps: ProducerDeps, settings: ProducerSettings, tools: RegionTools) -> None:
        super().__init__(deps, settings)
        self._tools = tools
        self._media = RegionMedia(deps.footage, tools.quality, settings.work_root)

    def start_region(self, candidate: MomentCandidate) -> bool:
        store, progress = self._deps.store, current_progress()
        if store.has_overlapping_moment(candidate.stream.video_id, candidate.window):
            reason = "Overlaps a moment that was already processed"
            progress.item(candidate.id, ItemStatus.SKIPPED, reason=reason)
            progress.note(f"Region {_label(candidate)} skipped: {reason.lower()}")
            self._pass(progress, REGION_STAGES)
            return False
        store.save_moment(candidate)
        progress.item(candidate.id, ItemStatus.RUNNING)
        return True

    def download_region(self, candidate: MomentCandidate, context: RegionContext) -> Path:
        return self._media.region(candidate, context.analysis_height)

    def fail_region(self, candidate: MomentCandidate, error: ExternalServiceError) -> None:
        progress = current_progress()
        log.warning("region %s failed: %s", candidate.id, error)
        self._deps.store.mark_moment(candidate.id, MomentStatus.FAILED, str(error)[:500])
        progress.item(candidate.id, ItemStatus.FAILED, reason=str(error)[:200])
        progress.note(f"Region {_label(candidate)} failed: {str(error)[:200]}")
        self._forget(candidate)

    def prepare_region(
        self, candidate: MomentCandidate, context: RegionContext, footage: Path
    ) -> TrimmedClip | None:
        try:
            return self._prepare(candidate, context, footage, current_progress())
        except ExternalServiceError as exc:
            self.fail_region(candidate, exc)
            return None

    def rate_region(self, trimmed: TrimmedClip, candidate: MomentCandidate) -> PreparedClip | None:
        try:
            return self._rated(trimmed, candidate, current_progress())
        except ExternalServiceError as exc:
            self.fail_region(candidate, exc)
            return None

    def discard(self, prepared: PreparedClip, reason: str) -> None:
        self._deps.store.mark_moment(prepared.candidate.id, MomentStatus.REJECTED, reason[:500])
        progress = current_progress()
        progress.item(prepared.candidate.id, ItemStatus.REJECTED, reason=reason[:200])
        progress.note(f"Region {video_time(prepared.candidate.window.start)} not used: {reason}")
        self._forget(prepared.candidate)

    # -- the steps ---------------------------------------------------------------------------

    def _prepare(
        self,
        candidate: MomentCandidate,
        context: RegionContext,
        region_file: Path,
        progress: ProgressSink,
    ) -> TrimmedClip:
        transcript = self._region_words(candidate, context, region_file, progress)
        trim = choose_trim(self._tools.trimmer, candidate, transcript, context)
        clip_file = region_file.parent / CLIP_FILE
        with timed("cut"):
            self._tools.cutter.cut(region_file, trim.start_s, trim.end_s, clip_file)
        region_file.unlink(missing_ok=True)  # only the clip is used from here on
        progress.item_done(TRIMMING)
        sliced = slice_transcript(transcript, trim.start_s, trim.end_s)
        return TrimmedClip(candidate, clip_file, sliced, trim, context.analysis_height)

    def _region_words(
        self,
        candidate: MomentCandidate,
        context: RegionContext,
        region_file: Path,
        progress: ProgressSink,
    ) -> Transcript:
        """The words of the whole-video speech pass when there is one (no second Whisper run),
        otherwise the quick transcription of the region."""
        progress.enter(TRANSCRIBING, "Transcribing the speech")
        subtitles = self._tools.analysis or self._deps.subtitles
        hint = subtitle_context(candidate.stream)
        if context.speech is not None:
            transcript = subtitles.finish(context.speech, hint)
        else:
            with timed("quick transcription"):
                transcript = subtitles.run(region_file, hint)
        progress.item_done(TRANSCRIBING)
        return transcript

    def _rated(
        self, trimmed: TrimmedClip, candidate: MomentCandidate, progress: ProgressSink
    ) -> PreparedClip | None:
        """Only a 0 (unusable or sensitive) is rejected here: the best clips are chosen among all
        the rated ones, those under ``min_viral_score`` only to reach the number asked for."""
        trim = trimmed.trim
        chat = _shifted(candidate.chat_lines, trim)
        spike = min(max(candidate.spike_offset_s - trim.start_s, 0.0), trim.duration_s)
        progress.enter(RATING, "Asking the AI to rate the clip")
        with timed("AI rating"):
            verdict = self._mask_verdict(
                self._deps.judge.judge(
                    _judge_input(replace(candidate, chat_lines=chat), trimmed.transcript)
                )
            )
        progress.item_done(RATING)
        if verdict.viral_score <= 0:
            self._reject(candidate, verdict, progress, _label(candidate))
            return None
        meets = verdict.is_publishable(self._settings.min_viral_score)
        progress.note(
            f"Region {_label(candidate)} rated {verdict.viral_score}/10: {verdict.reason}"
        )
        return PreparedClip(
            candidate, trimmed.source, trimmed.transcript, verdict, trim, chat, spike,
            trimmed.analysis_height, meets,
        )  # fmt: skip

    def _reject(
        self, candidate: MomentCandidate, verdict: Verdict, progress: ProgressSink, label: str
    ) -> None:
        reason = f"score {verdict.viral_score}: {verdict.reason}"
        self._deps.store.mark_moment(candidate.id, MomentStatus.REJECTED, reason[:500])
        progress.item(candidate.id, ItemStatus.REJECTED, reason=reason[:200])
        progress.note(f"Region {label} rejected by AI: {reason}")
        self._forget(candidate)

    def _forget(self, candidate: MomentCandidate) -> None:
        """A region that will not become a clip is never reused: free its downloaded footage."""
        shutil.rmtree(self._settings.work_root / candidate.id, ignore_errors=True)

    @staticmethod
    def _pass(progress: ProgressSink, stages: tuple[str, ...]) -> None:
        for stage in stages:
            progress.item_done(stage)
