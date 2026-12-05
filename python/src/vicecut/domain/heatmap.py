"""YouTube's "Most replayed" curve to peaks.

The curve has 100 buckets for the whole video, so on a 3 h video one bucket is about 108 s: it
marks a *region*, never an exact second. Peaks are local maxima that are high enough and stand out
from the typical (median) level.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from vicecut.domain.signals import HeatPoint, SignalPeak, clamp01


@dataclass(frozen=True, slots=True)
class HeatmapConfig:
    min_value: float = 0.5
    prominence: float = 0.15


def smooth(values: Sequence[float]) -> list[float]:
    """Three-point moving average (the ends use the points they have)."""
    out: list[float] = []
    for i in range(len(values)):
        window = values[max(i - 1, 0) : i + 2]
        out.append(sum(window) / len(window))
    return out


def heatmap_peaks(points: Sequence[HeatPoint], config: HeatmapConfig) -> tuple[SignalPeak, ...]:
    """Peaks of the smoothed curve, strongest first. A flat or empty curve gives none."""
    if len(points) < 3:
        return ()
    levels = smooth([p.value for p in points])
    baseline = median(levels)
    found: dict[int, SignalPeak] = {}
    for i in range(1, len(levels) - 1):
        level = levels[i]
        if level < levels[i - 1] or level <= levels[i + 1]:
            continue  # not a local maximum (a plateau counts once: at its last bucket)
        if level < config.min_value or level - baseline < config.prominence:
            continue
        # smoothing blurs the position: the peak sits at the highest raw bucket next to it
        raw = max(range(i - 1, i + 2), key=lambda j: points[j].value)
        point = points[raw]
        centre = (point.start_s + point.end_s) / 2
        found[raw] = SignalPeak(centre, clamp01(level), {"heatmap_value": round(point.value, 3)})
    return tuple(sorted(found.values(), key=lambda p: -p.strength))
