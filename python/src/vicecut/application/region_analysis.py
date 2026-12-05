"""The regions of one past video's scan: recorded, downloaded several at once, then transcribed,
trimmed and rated.

The AI steps run in workers, several at once (``ai.llm_parallel``). Ollama answers 4 requests
together in 43 % of the time 4 one after another take (measured 2026-11-29). Whisper takes the
regions one at a time, behind its model lock.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from vicecut.application.parallel import in_completion_order, reporting
from vicecut.application.ports import IdFactory
from vicecut.application.ports.moments import (
    PreparedClip,
    RegionContext,
    RegionProducer,
    TrimmedClip,
)
from vicecut.application.progress import DOWNLOADING, REGION_STAGES, current_progress, video_time
from vicecut.application.region_candidates import Audience, region_candidate
from vicecut.application.step_times import timed
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.clip_trim import slice_transcript
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import MomentCandidate, Transcript
from vicecut.domain.progress import ItemStatus
from vicecut.domain.regions import Region
from vicecut.domain.video import VideoMetadata

_Outcome = Path | ExternalServiceError  # a downloaded file, or why there is none


@dataclass(slots=True)
class ScanRun:
    """One scan's settings and what it has looked at so far."""

    settings: AppSettings
    video: VideoMetadata
    regions: list[Region] = field(default_factory=list)
    waiting: list[tuple[Region, TrimmedClip]] = field(default_factory=list)  # for the chat
    prepared: list[PreparedClip] = field(default_factory=list)
    speech: Transcript | None = None  # the whole video's speech, when the speech source read it

    def context(self, region: Region) -> RegionContext:
        moments, detection = self.settings.moments, self.settings.detection
        limits = moments.trim_limits(detection.pre_roll_s, detection.post_roll_s)
        heard = self.speech and slice_transcript(self.speech, region.start_s, region.end_s)
        return RegionContext(
            limits, moments.ai_trim, region.peak_s, region.sources, moments.analysis_height, heard
        )

    def is_new(self, region: Region) -> bool:
        return not any(
            region.start_s < done.end_s and done.start_s < region.end_s for done in self.regions
        )

    @property
    def ai_workers(self) -> int:
        return self.settings.ai.llm_parallel


class RegionAnalysis:
    def __init__(self, producer: RegionProducer, ids: IdFactory) -> None:
        self._producer = producer
        self._ids = ids

    def rated(
        self, region: Region, trimmed: TrimmedClip, audience: Audience, run: ScanRun
    ) -> PreparedClip | None:
        candidate = region_candidate(trimmed.candidate.id, region, run.video, audience)
        return self._producer.rate_region(trimmed, candidate)

    def analyse(self, regions: Sequence[Region], audience: Audience, run: ScanRun) -> None:
        """Each region, once it has arrived, is transcribed, trimmed and rated by an AI worker
        while the others still download; the rated ones join ``run.prepared``."""
        progress = current_progress()
        live = self._started(regions, audience, run)

        def analysed(item: tuple[Region, MomentCandidate, Path]) -> PreparedClip | None:
            region, candidate, footage = item
            trimmed = self._producer.prepare_region(candidate, run.context(region), footage)
            return None if trimmed is None else self.rated(region, trimmed, audience, run)

        with ThreadPoolExecutor(max_workers=run.ai_workers) as pool:
            pending = []
            for (region, candidate), outcome in self._downloads(live, run):
                progress.item_done(DOWNLOADING)
                if isinstance(outcome, ExternalServiceError):
                    self._producer.fail_region(candidate, outcome)
                    continue
                _note_download(candidate, outcome)
                pending.append(pool.submit(reporting(analysed), (region, candidate, outcome)))
            run.prepared += [item for item in (f.result() for f in pending) if item is not None]

    def prepared(
        self, regions: Sequence[Region], audience: Audience, run: ScanRun
    ) -> Iterator[tuple[Region, TrimmedClip]]:
        """While the chat loads: downloaded several at once, each transcribed and trimmed as soon
        as it has arrived; the rating waits for the chat."""
        progress = current_progress()
        for (region, candidate), outcome in self._downloads(
            self._started(regions, audience, run), run
        ):
            progress.item_done(DOWNLOADING)
            if isinstance(outcome, ExternalServiceError):
                self._producer.fail_region(candidate, outcome)
                continue
            _note_download(candidate, outcome)
            trimmed = self._producer.prepare_region(candidate, run.context(region), outcome)
            if trimmed is not None:
                yield region, trimmed

    def _started(
        self, regions: Sequence[Region], audience: Audience, run: ScanRun
    ) -> list[tuple[Region, MomentCandidate]]:
        """The regions recorded as moments, minus those overlapping one already processed."""
        progress = current_progress()
        made = [(r, region_candidate(self._ids.new_id(), r, run.video, audience)) for r in regions]
        for region, candidate in made:
            progress.item(candidate.id, ItemStatus.PENDING, label=_label(region))
        run.regions.extend(regions)
        progress.set_total(REGION_STAGES, len(run.regions))
        live = [(r, c) for r, c in made if self._producer.start_region(c)]
        if live:
            progress.enter(DOWNLOADING, f"Downloading {len(live)} region(s)")
        return live

    def _downloads(
        self, live: list[tuple[Region, MomentCandidate]], run: ScanRun
    ) -> Iterator[tuple[tuple[Region, MomentCandidate], _Outcome]]:
        workers = run.settings.moments.download_workers
        return in_completion_order(live, self._fetcher(run), workers)

    def _fetcher(self, run: ScanRun) -> Callable[[tuple[Region, MomentCandidate]], _Outcome]:
        def fetch(item: tuple[Region, MomentCandidate]) -> _Outcome:
            region, candidate = item
            try:
                with timed("region download"):
                    return self._producer.download_region(candidate, run.context(region))
            except ExternalServiceError as exc:
                return exc

        return fetch


def _note_download(candidate: MomentCandidate, footage: Path) -> None:
    span = f"{video_time(candidate.window.start)}-{video_time(candidate.window.end)}"
    current_progress().note(f"Downloaded region {span}: {footage.stat().st_size / 1e6:.1f} MB")


def _label(region: Region) -> str:
    return f"{video_time(region.peak_s)} · {' + '.join(region.sources)} · score {region.score:.2f}"
