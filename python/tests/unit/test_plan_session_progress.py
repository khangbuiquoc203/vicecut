"""A background moment source reports live once the scan waits for it (the speech of a long
video takes minutes and must not look stuck); before that its log lines are kept back."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from tests.unit.test_speech_source import UPLOAD
from tests.unit.test_vod_regions import Notes
from vicecut.application.moment_sources import ScanContext
from vicecut.application.plan_session import PlanSession
from vicecut.application.progress import SPEECH, current_progress, use_progress
from vicecut.domain.region_model import RegionConfig
from vicecut.domain.settings_sections import MomentsSettings
from vicecut.domain.signals import SignalPeak, SourceName, SourceSignal


@dataclass
class Job(Notes):
    """Records the stage moves and progress; ``live`` is set once the first note arrives."""

    entered: list[str] = field(default_factory=list)
    details: list[str] = field(default_factory=list)
    live: threading.Event = field(default_factory=threading.Event)

    def enter(self, stage: str, detail: str = "") -> None:
        self.entered.append(stage)

    def note(self, message: str) -> None:
        super().note(message)
        self.live.set()

    def update(
        self, fraction: float | None = None, detail: str | None = None, metrics: object = None
    ) -> None:
        self.details.append(detail or "")


@dataclass
class SlowSpeech:
    """Notes once, waits until that note reached the job, then reports progress."""

    job: Job
    name: SourceName = SourceName.SPEECH

    def collect(self, context: ScanContext) -> SourceSignal:
        progress = current_progress()
        progress.note("Speech: 120 lines heard")
        assert self.job.live.wait(5)
        progress.update(0.5, "The AI reads the speech: part 1 of 2")
        return SourceSignal(self.name, (SignalPeak(600.0, 1.0),))


def test_a_background_source_reports_live_once_the_scan_waits_for_it() -> None:
    job = Job()
    with use_progress(job):
        session = PlanSession(
            [SlowSpeech(job)], ScanContext(UPLOAD, MomentsSettings()), RegionConfig()
        )
        session.finish()
    assert SPEECH in job.entered
    assert job.lines[0] == "Speech: 120 lines heard"
    assert "The AI reads the speech: part 1 of 2" in job.details
