"""Posting cadence rules per TikTok account."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True, slots=True)
class CadencePolicy:
    """At most ``max_per_day`` posts in any rolling 24 h, spaced ``min_spacing`` apart."""

    max_per_day: int = 6
    min_spacing: timedelta = timedelta(minutes=90)

    def next_allowed_at(self, published_at: Sequence[datetime], now: datetime) -> datetime:
        """Earliest time a new post is allowed, given previous publish times."""
        recent = sorted(t for t in published_at if t > now - timedelta(days=1))
        candidates = [now]
        if recent:
            candidates.append(recent[-1] + self.min_spacing)
        if len(recent) >= self.max_per_day:
            candidates.append(recent[-self.max_per_day] + timedelta(days=1))
        return max(candidates)

    def can_post(self, published_at: Sequence[datetime], now: datetime) -> bool:
        return self.next_allowed_at(published_at, now) <= now
