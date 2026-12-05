"""Chat-velocity spike detection.

A spike fires when the short-term message rate ("burst") exceeds the channel's recent
baseline by an adaptive ratio. Bigger channels have noisier chat, so they need a smaller
ratio; small channels need a larger one to avoid firing on a handful of messages.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from vicecut.domain.models import TimeWindow

MIN_BASELINE_RATE = 0.05


@dataclass(frozen=True, slots=True)
class SpikeConfig:
    burst_window_s: float = 5.0
    baseline_window_s: float = 300.0
    warmup_s: float = 60.0
    ratio_small_channel: float = 3.0
    ratio_large_channel: float = 1.8
    small_channel_viewers: int = 300
    large_channel_viewers: int = 20_000
    min_burst_rate: float = 0.8
    debounce_s: float = 45.0
    pre_roll_s: float = 30.0
    post_roll_s: float = 15.0

    def ratio_for(self, viewers: int) -> float:
        """Linear interpolation of the firing ratio between small and large channels."""
        if viewers <= self.small_channel_viewers:
            return self.ratio_small_channel
        if viewers >= self.large_channel_viewers:
            return self.ratio_large_channel
        span = self.large_channel_viewers - self.small_channel_viewers
        progress = (viewers - self.small_channel_viewers) / span
        return self.ratio_small_channel + progress * (
            self.ratio_large_channel - self.ratio_small_channel
        )


@dataclass(frozen=True, slots=True)
class Spike:
    at: float
    burst_rate: float
    baseline_rate: float
    ratio: float

    def window(self, config: SpikeConfig) -> TimeWindow:
        """Chat reacts after the moment happens, so the clip starts well before the spike."""
        return TimeWindow(max(0.0, self.at - config.pre_roll_s), self.at + config.post_roll_s)


class ChatSpikeDetector:
    """Stateful detector fed one message timestamp at a time, in (roughly) increasing order."""

    def __init__(self, config: SpikeConfig, viewers: int) -> None:
        self._config = config
        self._threshold = config.ratio_for(viewers)
        self._times: deque[float] = deque()
        self._first_t: float | None = None
        self._last_fire: float | None = None

    def observe(self, t: float) -> Spike | None:
        """Record a message at time ``t``; return a Spike if this message triggers one."""
        if self._first_t is None:
            self._first_t = t
        self._times.append(t)
        self._evict_older_than(t - self._config.baseline_window_s)
        if t - self._first_t < self._config.warmup_s or self._in_debounce(t):
            return None
        burst = self._burst_rate(t)
        baseline = self._baseline_rate(t)
        ratio = burst / max(baseline, MIN_BASELINE_RATE)
        if burst < self._config.min_burst_rate or ratio < self._threshold:
            return None
        self._last_fire = t
        return Spike(at=t, burst_rate=burst, baseline_rate=baseline, ratio=ratio)

    def _evict_older_than(self, cutoff: float) -> None:
        while self._times and self._times[0] < cutoff:
            self._times.popleft()

    def _in_debounce(self, t: float) -> bool:
        return self._last_fire is not None and t - self._last_fire < self._config.debounce_s

    def _burst_rate(self, t: float) -> float:
        cutoff = t - self._config.burst_window_s
        count = 0
        for ts in reversed(self._times):
            if ts <= cutoff:
                break
            count += 1
        return count / self._config.burst_window_s

    def _baseline_rate(self, t: float) -> float:
        first_t = t if self._first_t is None else self._first_t
        burst_cutoff = t - self._config.burst_window_s
        older = sum(1 for ts in self._times if ts <= burst_cutoff)
        observed = min(self._config.baseline_window_s, t - first_t)
        span = max(observed - self._config.burst_window_s, self._config.burst_window_s)
        return older / span
