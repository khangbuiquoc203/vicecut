"""What the producers know about a clip's picture: the webcam overlay of its video and what an AI
that sees the frames says it shows. Without the tools, every clip passes and has no webcam."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from vicecut.application.ports.screen import SceneInspector, WebcamFinder
from vicecut.application.progress import ProgressSink
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.screen import SceneReport, Webcam

log = logging.getLogger(__name__)
UNCHECKED = SceneReport("", is_target_game=True, confidence=0.0)


class NoWebcamFinder:
    def find(self, footage: Sequence[Path]) -> Webcam | None:
        return None


class NoSceneCheck:
    def inspect(self, clip: Path) -> SceneReport:
        return UNCHECKED

    def release(self) -> None:
        return None


@dataclass(frozen=True, slots=True)
class ScreenTools:
    webcams: WebcamFinder = field(default_factory=NoWebcamFinder)
    scenes: SceneInspector = field(default_factory=NoSceneCheck)

    def look(self, clip: Path, progress: ProgressSink) -> SceneReport:
        """What the picture shows; a check that cannot run lets the clip through (with a note)."""
        try:
            return self.scenes.inspect(clip)
        except ExternalServiceError as exc:
            log.warning("picture check skipped for %s: %s", clip, exc)
            progress.note(f"Picture check skipped: {str(exc)[:150]}")
            return UNCHECKED

    def release(self) -> None:
        """Free the vision model; a failure only costs memory until it unloads by itself."""
        try:
            self.scenes.release()
        except ExternalServiceError as exc:
            log.warning("vision model not released: %s", exc)


@dataclass(frozen=True, slots=True)
class Look:
    """What a clip's hook and render use from its picture."""

    scene: str = ""
    webcam: Webcam | None = None


def other_game_reason(report: SceneReport) -> str:
    shown = report.game or "something else"
    return f"the picture is not GTA VI ({shown}): {report.description}"[:300]
