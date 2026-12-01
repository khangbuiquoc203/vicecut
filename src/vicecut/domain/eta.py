"""Remaining-time estimate: an exponentially weighted moving average of progress speed.

Not enough data (fewer than ``MIN_SAMPLES`` samples or less than ``MIN_SECONDS`` of history)
means ``None``: better no number than an invented one.
"""

from __future__ import annotations

from dataclasses import dataclass

MIN_SAMPLES = 3
MIN_SECONDS = 5.0
MIN_PROGRESS = 0.01  # less than 1 % done is too little to extrapolate from
MAX_ETA_S = 24 * 3600.0  # a longer answer is noise, not a forecast
ALPHA = 0.3


@dataclass(frozen=True, slots=True)
class SpeedEstimate:
    """Speed in fraction per second. ``observe`` returns a new estimate."""

    samples: int = 0
    first_t: float = 0.0
    last_t: float = 0.0
    last_fraction: float = 0.0
    speed: float | None = None
    first_fraction: float = 0.0

    def observe(self, t: float, fraction: float) -> SpeedEstimate:
        if self.samples == 0:
            return SpeedEstimate(1, t, t, fraction, None, fraction)
        elapsed = t - self.last_t
        if elapsed <= 0:
            return self
        instant = max(fraction - self.last_fraction, 0.0) / elapsed
        speed = instant if self.speed is None else ALPHA * instant + (1 - ALPHA) * self.speed
        return SpeedEstimate(
            self.samples + 1, self.first_t, t, fraction, speed, self.first_fraction
        )

    @property
    def reliable(self) -> bool:
        return (
            self.samples >= MIN_SAMPLES
            and self.last_t - self.first_t >= MIN_SECONDS
            and self.last_fraction - self.first_fraction >= MIN_PROGRESS
            and self.speed is not None
            and self.speed > 0
        )

    def seconds_left(self, fraction: float) -> float | None:
        if not self.reliable or self.speed is None:
            return None
        left = max(1.0 - fraction, 0.0) / self.speed
        return left if left <= MAX_ETA_S else None

    def seconds_total(self) -> float | None:
        """How long the whole stage takes at the current speed."""
        total = 1.0 / self.speed if self.reliable and self.speed else None
        return total if total is not None and total <= MAX_ETA_S else None
