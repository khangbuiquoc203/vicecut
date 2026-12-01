"""How many clips a past video should give: a set number per hour of video (the owner aims for 5),
so a three-hour stream gives three times the clips of a one-hour one."""

from __future__ import annotations

import math

from vicecut.domain.errors import DomainError

MAX_CLIPS_PER_VIDEO = 40  # an 8-hour stream at 5 an hour; beyond that the scan takes hours
_HOUR_S = 3600.0


def clips_for(duration_s: float, per_hour: int) -> int:
    """At least one clip (the length may be unknown: 0), at most ``MAX_CLIPS_PER_VIDEO``; halves
    round up, so half an hour at 5 an hour gives 3."""
    if duration_s < 0 or per_hour < 1:
        raise DomainError(f"cannot budget {per_hour} clip(s) an hour for {duration_s} s")
    wanted = math.floor(duration_s / _HOUR_S * per_hour + 0.5)
    return min(max(wanted, 1), MAX_CLIPS_PER_VIDEO)
