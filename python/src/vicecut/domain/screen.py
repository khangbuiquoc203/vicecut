"""What is on the screen of a clip: the streamer's webcam (where it is) and what the picture shows.

Areas are shares of the frame (0-1), so a webcam found on the small copy of a video used to choose
the clips still fits the full-quality copy the clip is rendered from.
"""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.domain.errors import DomainError

# A "this is not the game" answer from the picture check counts only when the model is this sure.
MIN_GAME_CONFIDENCE = 0.6
_EDGE = 1e-6  # rounding slack at the frame's right and bottom edges

Point = tuple[float, float]
Size = tuple[int, int]


@dataclass(frozen=True, slots=True)
class ScreenArea:
    x: float
    y: float
    w: float
    h: float

    def __post_init__(self) -> None:
        if self.w <= 0 or self.h <= 0 or self.x < 0 or self.y < 0:
            raise DomainError(f"empty or negative screen area {self}")
        if self.x + self.w > 1 + _EDGE or self.y + self.h > 1 + _EDGE:
            raise DomainError(f"screen area {self} runs off the frame")

    @classmethod
    def of_pixels(cls, x: int, y: int, w: int, h: int, frame: Size) -> ScreenArea:
        width, height = frame
        return cls(x / width, y / height, w / width, h / height)

    def pixels(self, frame: Size) -> tuple[int, int, int, int]:
        width, height = frame
        return (
            round(self.x * width),
            round(self.y * height),
            round(self.w * width),
            round(self.h * height),
        )

    @property
    def centre(self) -> Point:
        return (self.x + self.w / 2, self.y + self.h / 2)

    def holds(self, point: Point) -> bool:
        px, py = point
        return self.x <= px <= self.x + self.w and self.y <= py <= self.y + self.h


@dataclass(frozen=True, slots=True)
class Webcam:
    """The webcam overlay of a video and the streamer's face in it."""

    box: ScreenArea
    face: ScreenArea

    def __post_init__(self) -> None:
        if not self.box.holds(self.face.centre):
            raise DomainError(f"face {self.face} is not inside the webcam {self.box}")


@dataclass(frozen=True, slots=True)
class SceneReport:
    """What an AI that sees the frames says a clip shows. ``description`` may be wrong in its
    details (a vision model invents some), so it is context, never a fact to quote."""

    game: str
    is_target_game: bool
    confidence: float
    description: str = ""
    action: int | None = None  # how much happens on screen, 0-10; None = not rated

    def __post_init__(self) -> None:
        if not 0 <= self.confidence <= 1:
            raise DomainError(f"confidence {self.confidence} is not a share")
        if self.action is not None and not 0 <= self.action <= 10:
            raise DomainError(f"action {self.action} is off the 0-10 scale")

    @property
    def shows_other_game(self) -> bool:
        return not self.is_target_game and self.confidence >= MIN_GAME_CONFIDENCE
