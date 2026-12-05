"""Regions that sit close together become one download."""

from __future__ import annotations

from collections.abc import Sequence

from vicecut.domain.region_model import Region


def merge_close(regions: Sequence[Region], merge_gap_s: float, max_region_s: float) -> list[Region]:
    """Two regions with a short gap between them are one download (when the union is not too long).
    The merged region keeps the stronger peak; the order (best first) is kept."""
    remaining = list(regions)
    if merge_gap_s <= 0:
        return remaining
    while (pair := _first_close_pair(remaining, merge_gap_s, max_region_s)) is not None:
        i, j = pair
        remaining[i] = _union(remaining[i], remaining[j])
        del remaining[j]
    return remaining


def _first_close_pair(
    regions: Sequence[Region], merge_gap_s: float, max_region_s: float
) -> tuple[int, int] | None:
    for i, first in enumerate(regions):
        for j in range(i + 1, len(regions)):
            other = regions[j]
            gap = max(first.start_s, other.start_s) - min(first.end_s, other.end_s)
            span = max(first.end_s, other.end_s) - min(first.start_s, other.start_s)
            if gap <= merge_gap_s and span <= max_region_s:
                return i, j
    return None


def _union(a: Region, b: Region) -> Region:
    lead = a if a.score >= b.score else b
    scores = {
        key: max(a.source_scores.get(key, 0.0), b.source_scores.get(key, 0.0))
        for key in {*a.source_scores, *b.source_scores}
    }
    return Region(
        min(a.start_s, b.start_s),
        max(a.end_s, b.end_s),
        lead.peak_s,
        max(a.score, b.score),
        dict(sorted(scores.items(), key=lambda item: -item[1])),
        {**b.detail, **a.detail},
    )
