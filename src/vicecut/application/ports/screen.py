"""What the clips look like: the webcam overlay of a video, and what a clip's picture shows."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from vicecut.domain.screen import SceneReport, Webcam


class WebcamFinder(Protocol):
    def find(self, footage: Sequence[Path]) -> Webcam | None:
        """The webcam of the video the footage files come from (moments far apart tell it best
        from a face in the game), or ``None`` when it has none or it is not certain."""
        ...


class SceneInspector(Protocol):
    def inspect(self, clip: Path) -> SceneReport:
        """What an AI that sees the clip's frames says it shows. Raises
        ``ExternalServiceError`` when the check cannot be done."""
        ...

    def release(self) -> None:
        """Free the model's memory now: Whisper needs the GPU next (two models do not fit)."""
        ...
