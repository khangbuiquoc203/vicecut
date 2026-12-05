"""What the producers do with a clip's picture: a clip of another game is dropped, the webcam the
video has goes to the renderer, and a picture check that cannot run lets the clip through."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from tests.fakes import FakeClock
from tests.unit.test_use_cases import Collector, ProducerFakes, candidate, producer
from vicecut.application.progress import NullProgress, use_progress
from vicecut.application.progress_tracker import ProgressTracker
from vicecut.application.screen_checks import UNCHECKED, ScreenTools, other_game_reason
from vicecut.application.use_cases.job_handlers import SCAN_VOD_STAGES
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.progress import ItemStatus
from vicecut.domain.screen import SceneReport, ScreenArea, Webcam

WEBCAM = Webcam(ScreenArea(0.0, 0.4, 0.2, 0.4), ScreenArea(0.08, 0.5, 0.05, 0.1))
OTHER_GAME = SceneReport("Tenebrae Lux", False, 0.95, "Màn hình giới thiệu của một game khác")
GTA = SceneReport("GTA 6", True, 0.95, "Nhân vật đứng bên đường")


@dataclass
class Scenes:
    report: SceneReport | None  # None: the check fails
    seen: list[Path] = field(default_factory=list)
    released: int = 0

    def release(self) -> None:
        self.released += 1
        if self.report is None:
            raise ExternalServiceError("server down")

    def inspect(self, clip: Path) -> SceneReport:
        self.seen.append(clip)
        if self.report is None:
            raise ExternalServiceError("model 'gemma3:12b' not found")
        return self.report


@dataclass
class Webcams:
    found: Webcam | None
    footage: list[Path] = field(default_factory=list)

    def find(self, footage: Sequence[Path]) -> Webcam | None:
        self.footage = list(footage)
        return self.found


def test_a_moment_showing_another_game_is_rejected_before_the_hook(tmp_path: Path) -> None:
    sink = Collector()
    tracker = ProgressTracker(SCAN_VOD_STAGES, FakeClock(), sink)
    fakes = ProducerFakes(screen=ScreenTools(Webcams(None), Scenes(OTHER_GAME)))
    with use_progress(tracker):
        assert producer(tmp_path, fakes=fakes)[0].produce(candidate()) is None
    (item,) = tracker.progress.items
    assert item.status is ItemStatus.REJECTED and "not GTA VI" in (item.reason or "")
    assert fakes.renderer.requests == [] and fakes.hook_writer.requests == []


def test_the_webcam_and_the_picture_go_to_the_hook_and_the_render(tmp_path: Path) -> None:
    webcams, scenes = Webcams(WEBCAM), Scenes(GTA)
    fakes = ProducerFakes(screen=ScreenTools(webcams, scenes))
    assert producer(tmp_path, fakes=fakes)[0].produce(candidate()) is not None
    (request,) = fakes.renderer.requests
    assert request.webcam == WEBCAM and webcams.footage == [request.source]
    assert fakes.hook_writer.requests[0].scene == "Nhân vật đứng bên đường"
    assert scenes.released == 1  # freed before the next moment's speech recognition


def test_a_failed_release_only_costs_memory() -> None:
    ScreenTools(scenes=Scenes(None)).release()  # no error


def test_a_picture_check_that_cannot_run_lets_the_clip_through() -> None:
    sink = Collector()
    tracker = ProgressTracker(SCAN_VOD_STAGES, FakeClock(), sink)
    report = ScreenTools(scenes=Scenes(None)).look(Path("c.mp4"), tracker)
    assert report is UNCHECKED and not report.shows_other_game
    assert any("Picture check skipped" in line for line in sink.lines)


def test_without_the_tools_nothing_is_checked_and_there_is_no_webcam() -> None:
    tools = ScreenTools()
    assert tools.look(Path("c.mp4"), NullProgress()) is UNCHECKED
    assert tools.webcams.find([Path("c.mp4")]) is None


def test_the_reason_names_what_was_shown() -> None:
    assert other_game_reason(OTHER_GAME).startswith("the picture is not GTA VI (Tenebrae Lux)")
