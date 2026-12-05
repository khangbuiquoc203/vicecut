"""Use case: mine a past video (VOD) for its best moments.

Signals (chat replay, comment timestamps, "Most replayed", audio loudness) point at *regions*;
only those regions are downloaded; the AI picks the exact clip inside each; the best clips are
rendered. The whole video is never downloaded (only its audio track, to measure loudness).

While a long chat replay is still loading, the regions the other signals found are already
downloaded, transcribed and trimmed; they are rated only once the chat is in, since the AI judge
rates on what the audience did (a region rated without its chat was rated low: measured, ADR 0007).
The plan from every signal then adds the regions not looked at yet.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from vicecut.application.finish_clips import ClipFinisher, Workers
from vicecut.application.moment_plan import CompositeMomentSource
from vicecut.application.parallel import in_parallel
from vicecut.application.plan_session import PlanSession
from vicecut.application.ports import IdFactory, SettingsProvider
from vicecut.application.ports.moments import (
    RegionProducer,
    VideoInspector,
)
from vicecut.application.progress import (
    METADATA,
    REGION_STAGES,
    current_progress,
    video_time,
)
from vicecut.application.publish import PublishService
from vicecut.application.region_analysis import RegionAnalysis, ScanRun
from vicecut.application.region_candidates import Audience
from vicecut.application.step_times import StepTimes, timed, use_step_times
from vicecut.domain.clip_budget import clips_for
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import ProducedClip
from vicecut.domain.video import VideoMetadata

log = logging.getLogger(__name__)
_Outcome = Path | ExternalServiceError  # a downloaded file, or why there is none


@dataclass(frozen=True, slots=True)
class VodScanResult:
    candidates: int  # regions that were looked at
    produced: tuple[ProducedClip, ...]
    video_id: str = ""
    title: str = ""


class VodScanner:
    """Metadata → signals → regions → download only those → AI trim and rating → best clips."""

    def __init__(
        self,
        inspector: VideoInspector,
        planner: CompositeMomentSource,
        producer: RegionProducer,
        ids: IdFactory,
        settings: SettingsProvider,
        publisher: PublishService | None,
    ) -> None:
        self._inspector = inspector
        self._planner = planner
        self._producer = producer
        self._finisher = ClipFinisher(producer)
        self._regions = RegionAnalysis(producer, ids)
        self._settings = settings
        self._publisher = publisher

    def scan(self, url: str, max_clips: int | None) -> VodScanResult:
        """``max_clips=None``: ``videos.clips_per_hour`` of the video's length (``clip_budget``)."""
        times = StepTimes()
        with use_step_times(times):
            result = self._scan(url, max_clips)
        current_progress().note(times.summary())
        return result

    def _scan(self, url: str, asked: int | None) -> VodScanResult:
        run = ScanRun(self._settings.current(), self._video(url))
        max_clips = asked or _budget(run)
        session = self._planner.start(run.video, max_clips)
        try:
            self._while_the_chat_loads(session, run)
            plan = session.finish()
        except BaseException:
            session.abort()
            raise
        run.speech = plan.speech
        audience = Audience(plan.chat_messages, plan.comments)
        waiting, run.waiting = run.waiting, []
        rated = in_parallel(
            waiting, lambda w: self._regions.rated(*w, audience, run), run.ai_workers
        )
        run.prepared += [item for item in rated if item is not None]
        self._regions.analyse([r for r in plan.regions if run.is_new(r)], audience, run)
        progress = current_progress()
        for stage in REGION_STAGES:
            progress.complete(stage)
        if not run.regions:
            progress.note("No region stood out: nothing to download")
        workers = Workers(run.settings.moments.download_workers, run.ai_workers)
        produced = self._finisher.render_best(run.prepared, max_clips, workers, progress)
        if self._publisher is not None:
            for item in produced:
                self._publisher.enqueue(item)
        stream = run.video.stream
        return VodScanResult(len(run.regions), tuple(produced), stream.video_id, stream.title)

    def _video(self, url: str) -> VideoMetadata:
        progress = current_progress()
        progress.enter(METADATA, "Reading the video's details")
        with timed("video details"):
            video = self._inspector.inspect(url)
        progress.note(
            f"Video: {video.stream.title} ({video.stream.channel.name}), "
            f"{video_time(video.duration_s)}, "
            f"{'Most replayed available' if video.heatmap else 'no Most replayed data'}"
        )
        progress.complete(METADATA)
        return video

    def _while_the_chat_loads(self, session: PlanSession, run: ScanRun) -> None:
        """Download, transcribe and trim what the other signals found, one region at a time, until
        the chat is in; the rating waits for the chat."""
        if not session.chat_pending():
            return
        early = session.early_regions()
        run.speech = session.speech()
        progress = current_progress()
        if early:
            progress.note(f"While the chat replay loads: {len(early)} region(s) from the others")
        audience = Audience(comments=session.comments())
        for region in early:
            if not session.chat_pending():
                break
            run.waiting.extend(self._regions.prepared([region], audience, run))
        if run.waiting:
            progress.note(f"{len(run.waiting)} region(s) ready before the chat replay was in")


def _budget(run: ScanRun) -> int:
    per_hour = run.settings.videos.clips_per_hour
    length = run.video.duration_s
    clips = clips_for(length, per_hour)
    current_progress().note(
        f"Aiming for {clips} clip(s): {per_hour} per hour of video ({video_time(length)})"
    )
    return clips
