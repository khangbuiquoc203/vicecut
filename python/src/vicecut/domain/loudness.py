"""Loud moments from a per-second loudness curve, with fewer false alarms than "louder than usual".

A second counts as loud when it is well above its *local* background (the median of the last and
next few minutes), not above the whole video. A peak must last a couple of seconds. Steady loud
passages with little variation (background music) lose most of their score. The first and last
stretch of a video (intro, outro) are ignored by the region builder, not here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median, pstdev

from vicecut.domain.signals import SignalPeak, clamp01

_BASELINE_STEP = 5  # the local median is computed every 5 s and held in between
_MERGE_S = 20  # peaks closer than this are one moment
_MUSIC_MIN_RUN_S = 8  # only a passage this long can be called steady music
_HEADROOM_DB = 12.0  # a peak this far above the threshold has full strength


@dataclass(frozen=True, slots=True)
class LoudnessConfig:
    baseline_window_s: float = 300.0
    min_over_baseline_db: float = 6.0
    min_duration_s: float = 2.0
    music_std_db: float = 1.2  # less variation than this inside a long loud passage = steady music
    music_penalty: float = 0.4
    max_peaks: int = 40


def local_baseline(values: Sequence[float], window_s: float) -> list[float]:
    """Median of a sliding window (about ``window_s`` seconds, centred) for every second."""
    half = max(int(window_s // 2), 1)
    anchors: dict[int, float] = {}
    for i in range(0, len(values), _BASELINE_STEP):
        anchors[i] = median(values[max(i - half, 0) : i + half + 1])
    return [anchors[(i // _BASELINE_STEP) * _BASELINE_STEP] for i in range(len(values))]


def loudness_peaks(
    db_per_second: Sequence[float], config: LoudnessConfig
) -> tuple[SignalPeak, ...]:
    """Loud, sustained, non-musical peaks of a 1 Hz loudness curve (dB), strongest first."""
    values = list(db_per_second)
    if len(values) < config.min_duration_s * 2:
        return ()
    baseline = local_baseline(values, config.baseline_window_s)
    excess = [v - b for v, b in zip(values, baseline, strict=True)]
    found = [_peak(values, excess, run, config) for run in _runs(excess, config)]
    merged = _merge(sorted(found, key=lambda p: -p.strength))
    return tuple(merged[: config.max_peaks])


def _runs(excess: Sequence[float], config: LoudnessConfig) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for i, over in enumerate([*excess, float("-inf")]):
        if over >= config.min_over_baseline_db and start is None:
            start = i
        elif over < config.min_over_baseline_db and start is not None:
            if i - start >= config.min_duration_s:
                runs.append((start, i))
            start = None
    return runs


def _peak(
    values: Sequence[float], excess: Sequence[float], run: tuple[int, int], config: LoudnessConfig
) -> SignalPeak:
    start, end = run
    top = max(range(start, end), key=lambda i: excess[i])
    strength = clamp01((excess[top] - config.min_over_baseline_db) / _HEADROOM_DB + 0.3)
    inside = values[start:end]
    if len(inside) >= _MUSIC_MIN_RUN_S and pstdev(inside) < config.music_std_db:
        strength *= config.music_penalty
    return SignalPeak(
        float(top),
        clamp01(strength),
        {"over_baseline_db": round(excess[top], 1), "duration_s": float(end - start)},
    )


def _merge(ranked: Sequence[SignalPeak]) -> list[SignalPeak]:
    kept: list[SignalPeak] = []
    for peak in ranked:  # strongest first: a weaker neighbour is dropped
        if all(abs(peak.center_s - k.center_s) >= _MERGE_S for k in kept):
            kept.append(peak)
    return kept
