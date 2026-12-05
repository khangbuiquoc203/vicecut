"""The composite that combines the moment sources into a ``ScanPlan`` (Composite).

``CompositeMomentSource`` runs the enabled sources, tolerates a source that has no data or fails,
and turns what they found into regions (``domain.regions``). How the sources run (in the
background, with an early look at the regions while the chat replay loads) is ``PlanSession``.
"""

from __future__ import annotations

from collections.abc import Sequence

from vicecut.application.moment_sources import MomentSource, ScanContext, ScanPlan
from vicecut.application.plan_session import PlanSession
from vicecut.application.ports import SettingsProvider
from vicecut.domain.signals import SourceName
from vicecut.domain.video import VideoMetadata

_COST = (
    SourceName.HEATMAP,
    SourceName.COMMENTS,
    SourceName.CHAT,
    SourceName.LOUDNESS,
    SourceName.SPEECH,
)


class CompositeMomentSource:
    def __init__(self, sources: Sequence[MomentSource], settings: SettingsProvider) -> None:
        self._sources = sorted(sources, key=lambda s: _COST.index(s.name))
        self._settings = settings

    def start(self, video: VideoMetadata, max_clips: int) -> PlanSession:
        """Starts every enabled source; the session gives early regions and then the plan."""
        moments = self._settings.current().moments
        context = ScanContext(video, moments)
        return PlanSession(list(self._sources), context, moments.region_config(max_clips))

    def plan(self, video: VideoMetadata, max_clips: int) -> ScanPlan:
        return self.start(video, max_clips).finish()
