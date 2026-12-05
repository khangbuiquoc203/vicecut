"""What a moment source reports about one video: peaks on its timeline, and how far to trust them.

Four sources exist (chat replay, timestamps in comments, YouTube's "Most replayed" heatmap, audio
loudness). Each one returns a ``SourceSignal``; ``regions.build_regions`` combines them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType

from vicecut.domain.errors import DomainError


class SourceName(StrEnum):
    CHAT = "chat"
    COMMENTS = "comments"
    HEATMAP = "heatmap"
    LOUDNESS = "loudness"
    SPEECH = "speech"  # what the streamer says, for videos without a chat replay


@dataclass(frozen=True, slots=True)
class SignalPeak:
    """A point of interest: ``strength`` is 0-1 on the source's own scale; ``detail`` carries
    source-specific numbers worth keeping (the heatmap value, how many comments pointed here)."""

    center_s: float
    strength: float
    detail: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.center_s < 0 or not 0.0 <= self.strength <= 1.0:
            raise DomainError(f"bad signal peak: {self.center_s}s, strength {self.strength}")
        object.__setattr__(self, "detail", MappingProxyType(dict(self.detail)))


@dataclass(frozen=True, slots=True)
class SourceSignal:
    """The answer of one source. No peaks and a ``note`` = the source was skipped (and why)."""

    source: SourceName
    peaks: tuple[SignalPeak, ...] = ()
    confidence: float = 1.0
    note: str = ""

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise DomainError(f"confidence out of range: {self.confidence}")

    @property
    def available(self) -> bool:
        return bool(self.peaks) and self.confidence > 0


@dataclass(frozen=True, slots=True)
class HeatPoint:
    """One bucket of YouTube's "Most replayed" curve (``value`` normalised to 0-1)."""

    start_s: float
    end_s: float
    value: float


def clamp01(value: float) -> float:
    return min(max(value, 0.0), 1.0)
