"""The footage of a region: downloaded small for the AI, again in full quality for a kept clip.

Analysis (transcribing, trimming, rating) does not need a sharp picture, so a region is downloaded
at ``analysis_height``; only the seconds of a clip that will be rendered are downloaded again at
full height. Without a quality-aware footage source the region is simply fetched as it always was.
"""

from __future__ import annotations

from pathlib import Path

from vicecut.application.ports import FootageSource
from vicecut.application.ports.moments import QualityFootage
from vicecut.domain.clip_trim import Trim
from vicecut.domain.models import MomentCandidate, TimeWindow

FULL_HEIGHT = 1080
REGION_NAME = "source"
CLIP_NAME = "clip_hd"


class RegionMedia:
    def __init__(
        self, fallback: FootageSource, quality: QualityFootage | None, work_root: Path
    ) -> None:
        self._fallback = fallback
        self._quality = quality
        self._work_root = work_root

    def workdir(self, candidate: MomentCandidate) -> Path:
        path = self._work_root / candidate.id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def region(self, candidate: MomentCandidate, height: int) -> Path:
        """The region at (at most) ``height`` pixels."""
        workdir = self.workdir(candidate)
        if self._quality is None:
            return self._fallback.fetch(candidate.stream, candidate.window, workdir)
        return self._quality.fetch_at(candidate.stream, candidate.window, workdir, height)

    def sharp_clip(
        self, candidate: MomentCandidate, trim: Trim, analysis_height: int
    ) -> Path | None:
        """The chosen seconds in full quality; ``None`` when the analysis copy already is."""
        if self._quality is None or analysis_height >= FULL_HEIGHT:
            return None
        start = candidate.window.start
        window = TimeWindow(start + trim.start_s, start + trim.end_s)
        return self._quality.fetch_at(
            candidate.stream, window, self.workdir(candidate), FULL_HEIGHT, CLIP_NAME
        )
