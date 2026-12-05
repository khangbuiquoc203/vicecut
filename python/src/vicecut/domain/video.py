"""What is known about a video before anything is downloaded."""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.domain.models import LiveStream
from vicecut.domain.signals import HeatPoint


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    stream: LiveStream  # includes ``duration_s``
    heatmap: tuple[HeatPoint, ...] = ()  # YouTube's "Most replayed"; empty when YouTube has none
    chapters: int = 0  # how many chapters the uploader defined (a boundary hint, never a score)
    was_live: bool = False  # a finished live stream: it can have a chat replay

    @property
    def duration_s(self) -> float:
        return self.stream.duration_s
