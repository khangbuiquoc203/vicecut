"""Timestamps viewers write in comments ("12:34 cười xỉu") as a signal.

Pure functions: parse the mentions, drop impossible ones, pile them into bins weighted by the
comment's likes, and report the strongest bins as peaks. Comment text is untrusted data: only the
numbers matter and they are range-checked.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from math import sqrt

from vicecut.domain.signals import SignalPeak, clamp01

_STAMP = re.compile(r"(?<![\d:])(?:(\d{1,2}):)?([0-5]?\d):([0-5]\d)(?![\d:])")
FULL_CONFIDENCE_STAMPED = 8  # timestamped comments needed for full trust
_LIKE_CAP = 50  # one viral comment must not outweigh a crowd


@dataclass(frozen=True, slots=True)
class CommentText:
    text: str
    likes: int = 0


@dataclass(frozen=True, slots=True)
class StampedComment:
    """A comment that names times in the video (kept for the judge: it says what happened)."""

    times: tuple[float, ...]
    text: str
    likes: int = 0


@dataclass(frozen=True, slots=True)
class CommentPeaks:
    peaks: tuple[SignalPeak, ...]
    stamped_comments: int
    confidence: float


def parse_timestamps(text: str, duration_s: float) -> tuple[float, ...]:
    """Every ``mm:ss`` / ``h:mm:ss`` in the text that lies inside the video (after 0)."""
    found: list[float] = []
    for match in _STAMP.finditer(text):
        hours = int(match.group(1) or 0)
        seconds = hours * 3600 + int(match.group(2)) * 60 + int(match.group(3))
        if 0 < seconds <= duration_s:
            found.append(float(seconds))
    return tuple(found)


def comment_peaks(
    comments: Sequence[CommentText], duration_s: float, bin_s: float = 30.0, top: int = 12
) -> CommentPeaks:
    """Bins of ``bin_s`` seconds; a bin's weight is 1 per mention plus sqrt(likes) (capped)."""
    weight: dict[int, float] = defaultdict(float)
    stamped = 0
    for comment in comments:
        stamps = parse_timestamps(comment.text, duration_s)
        stamped += 1 if stamps else 0
        for second in set(stamps):  # the same time twice in one comment counts once
            weight[int(second // bin_s)] += 1.0 + sqrt(min(max(comment.likes, 0), _LIKE_CAP))
    confidence = clamp01(stamped / FULL_CONFIDENCE_STAMPED)
    if not weight:
        return CommentPeaks((), stamped, confidence)
    best = max(weight.values())
    ranked = sorted(weight.items(), key=lambda item: -item[1])[:top]
    peaks = tuple(
        SignalPeak(
            min((index + 0.5) * bin_s, duration_s),
            clamp01(value / best),
            {"mentions_weight": round(value, 2)},
        )
        for index, value in ranked
    )
    return CommentPeaks(peaks, stamped, confidence)


def stamped_comments(
    comments: Sequence[CommentText], duration_s: float
) -> tuple[StampedComment, ...]:
    """The comments that name at least one time inside the video."""
    found = ((parse_timestamps(c.text, duration_s), c) for c in comments)
    return tuple(StampedComment(times, c.text, c.likes) for times, c in found if times)
