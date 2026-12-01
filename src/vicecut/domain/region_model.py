"""The value objects of region selection: the configuration, a region and the plan."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from vicecut.domain.errors import DomainError
from vicecut.domain.signals import SourceName

DEFAULT_WEIGHTS: Mapping[SourceName, float] = MappingProxyType(
    {
        SourceName.CHAT: 1.0,
        SourceName.COMMENTS: 0.8,
        SourceName.HEATMAP: 0.7,
        SourceName.LOUDNESS: 0.5,
        SourceName.SPEECH: 0.9,
    }
)


@dataclass(frozen=True, slots=True)
class RegionConfig:
    padding_s: float = 20.0
    max_region_s: float = 120.0
    min_gap_s: float = 30.0
    skip_edges_pct: float = 2.0
    max_regions: int = 6
    loudness_only_max: int = 3
    min_region_s: float = 15.0
    merge_gap_s: float = 15.0  # regions this close become one download (0 = never)
    weights: Mapping[SourceName, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))

    def __post_init__(self) -> None:
        if self.padding_s < 0 or self.max_region_s < self.min_region_s or self.max_regions < 0:
            raise DomainError("invalid region configuration")
        if not 0 <= self.skip_edges_pct < 50:
            raise DomainError("skip_edges_pct must be in [0, 50)")


@dataclass(frozen=True, slots=True)
class Region:
    start_s: float
    end_s: float
    peak_s: float
    score: float
    source_scores: Mapping[str, float]
    detail: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0 <= self.start_s < self.end_s or not self.start_s <= self.peak_s <= self.end_s:
            raise DomainError(f"invalid region [{self.start_s}, {self.end_s}] peak {self.peak_s}")
        object.__setattr__(self, "source_scores", MappingProxyType(dict(self.source_scores)))
        object.__setattr__(self, "detail", MappingProxyType(dict(self.detail)))

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s

    @property
    def sources(self) -> tuple[str, ...]:
        return tuple(self.source_scores)


@dataclass(frozen=True, slots=True)
class DroppedRegion:
    region: Region
    reason: str


@dataclass(frozen=True, slots=True)
class RegionPlan:
    regions: tuple[Region, ...]
    dropped: tuple[DroppedRegion, ...] = ()
