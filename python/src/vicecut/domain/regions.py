"""From the peaks of several sources to a short list of regions worth downloading.

Each source's peaks are scored 0-1 *inside that source* (half by rank, half by raw strength); a
region's score is the weighted mean over the sources that had data for the video, each weighted by
its setting times how much evidence it had (``SourceSignal.confidence``). A region several sources
agree on therefore beats one that a single source found. Budgets keep the AI step affordable.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from vicecut.domain.region_merge import merge_close
from vicecut.domain.region_model import (
    DEFAULT_WEIGHTS,
    DroppedRegion,
    Region,
    RegionConfig,
    RegionPlan,
)
from vicecut.domain.signals import SignalPeak, SourceName, SourceSignal, clamp01

__all__ = [
    "DEFAULT_WEIGHTS",
    "DroppedRegion",
    "Region",
    "RegionConfig",
    "RegionPlan",
    "build_regions",
]


@dataclass(frozen=True, slots=True)
class _Scored:
    source: SourceName
    peak: SignalPeak
    score: float
    weight: float  # setting x confidence


def build_regions(
    signals: Sequence[SourceSignal], config: RegionConfig, duration_s: float
) -> RegionPlan:
    """The regions to download, best first, plus the ones left out and why."""
    scored = _score_peaks(signals, config, duration_s)
    total_weight = sum(
        config.weights.get(s.source, 0.0) * s.confidence for s in signals if s.available
    )
    if not scored or total_weight <= 0:
        return RegionPlan(())
    candidates = [
        _region(group, config, duration_s, total_weight) for group in _clusters(scored, config)
    ]
    ordered = sorted(candidates, key=lambda r: (-len(r.source_scores), -r.score))
    chosen, dropped = _budget(ordered, config)
    regions, overlapped = _without_overlap(chosen, config)
    return RegionPlan(
        tuple(merge_close(regions, config.merge_gap_s, config.max_region_s)),
        tuple(dropped + overlapped),
    )


def _score_peaks(
    signals: Sequence[SourceSignal], config: RegionConfig, duration_s: float
) -> list[_Scored]:
    low, high = (
        duration_s * config.skip_edges_pct / 100,
        duration_s * (1 - config.skip_edges_pct / 100),
    )
    out: list[_Scored] = []
    for signal in signals:
        weight = config.weights.get(signal.source, 0.0) * signal.confidence
        if weight <= 0:
            continue
        inside = sorted(
            (p for p in signal.peaks if low <= p.center_s <= high), key=lambda p: -p.strength
        )
        for rank, peak in enumerate(inside):
            rank_score = 1.0 - rank / len(inside)
            out.append(_Scored(signal.source, peak, 0.5 * rank_score + 0.5 * peak.strength, weight))
    return out


def _clusters(scored: Sequence[_Scored], config: RegionConfig) -> list[list[_Scored]]:
    link = max(config.min_gap_s, 2 * config.padding_s)
    longest = max(config.max_region_s - 2 * config.padding_s, 0.0)
    groups: list[list[_Scored]] = []
    for item in sorted(scored, key=lambda s: s.peak.center_s):
        group = groups[-1] if groups else None
        near = group is not None and item.peak.center_s - group[-1].peak.center_s <= link
        if group is not None and near and item.peak.center_s - group[0].peak.center_s <= longest:
            group.append(item)
        else:
            groups.append([item])
    return groups


def _region(
    group: Sequence[_Scored], config: RegionConfig, duration_s: float, total: float
) -> Region:
    lead = max(group, key=lambda s: s.score * s.weight)
    start = max(min(s.peak.center_s for s in group) - config.padding_s, 0.0)
    end = min(max(s.peak.center_s for s in group) + config.padding_s, duration_s)
    start, end = _fit(start, end, lead.peak.center_s, config, duration_s)
    best: dict[str, _Scored] = {}
    for item in group:
        if item.source not in best or item.score > best[item.source].score:
            best[item.source] = item
    score = sum(i.weight * i.score for i in best.values()) / total
    detail = {k: v for i in best.values() for k, v in i.peak.detail.items()}
    scores = {str(source): round(item.score, 3) for source, item in best.items()}
    return Region(start, end, lead.peak.center_s, clamp01(score), scores, detail)


def _fit(
    start: float, end: float, peak: float, config: RegionConfig, duration_s: float
) -> tuple[float, float]:
    """At most ``max_region_s`` (around the peak), at least ``min_region_s``, inside the video."""
    if end - start > config.max_region_s:
        start = min(max(peak - config.max_region_s / 2, 0.0), duration_s - config.max_region_s)
        start, end = max(start, 0.0), min(start + config.max_region_s, duration_s)
    if end - start < config.min_region_s:
        start = max(min(peak - config.min_region_s / 2, duration_s - config.min_region_s), 0.0)
        end = min(start + config.min_region_s, duration_s)
    return start, end


def _budget(
    ordered: Sequence[Region], config: RegionConfig
) -> tuple[list[Region], list[DroppedRegion]]:
    chosen: list[Region] = []
    dropped: list[DroppedRegion] = []
    loudness_only = 0
    for region in ordered:
        only_loud = region.sources == (SourceName.LOUDNESS.value,)
        if len(chosen) >= config.max_regions:
            dropped.append(
                DroppedRegion(region, f"over the budget of {config.max_regions} regions")
            )
        elif only_loud and loudness_only >= config.loudness_only_max:
            dropped.append(
                DroppedRegion(region, "only loudness pointed here and its limit was reached")
            )
        else:
            chosen.append(region)
            loudness_only += 1 if only_loud else 0
    return chosen, dropped


def _without_overlap(
    chosen: Sequence[Region], config: RegionConfig
) -> tuple[list[Region], list[DroppedRegion]]:
    """Better regions keep their span; a worse one is cut back or dropped if too little is left."""
    kept: list[Region] = []
    dropped: list[DroppedRegion] = []
    for region in chosen:
        start, end = region.start_s, region.end_s
        for other in kept:
            if start < other.end_s and other.start_s < end:
                start, end = _cut_back(region, other)
        if end - start < config.min_region_s or not start <= region.peak_s <= end:
            dropped.append(DroppedRegion(region, "overlaps a better region"))
        else:
            kept.append(replace(region, start_s=start, end_s=end))
    return kept, dropped


def _cut_back(region: Region, other: Region) -> tuple[float, float]:
    if region.peak_s < other.start_s:
        return region.start_s, min(region.end_s, other.start_s)
    return max(region.start_s, other.end_s), region.end_s
