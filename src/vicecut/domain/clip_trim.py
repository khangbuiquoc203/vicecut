"""Choosing the exact clip inside a downloaded region.

The AI proposes ``(start, end)`` in seconds from the region start. This module checks the proposal
and, when it is unusable, builds a default window around the peak. Both end on sentence boundaries
(a pause between words) so a clip never starts or stops in the middle of a sentence.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

from vicecut.domain.errors import DomainError
from vicecut.domain.models import Transcript, Word

PAUSE_S = 0.55  # a gap this long between words ends a sentence
SNAP_S = 4.0  # how far a cut may move to reach a sentence boundary


@dataclass(frozen=True, slots=True)
class TrimLimits:
    min_s: float = 15.0
    max_s: float = 60.0
    pre_roll_s: float = 30.0  # default window: this much before the peak ...
    post_roll_s: float = 15.0  # ... and this much after it

    def __post_init__(self) -> None:
        if not 0 < self.min_s <= self.max_s:
            raise DomainError("clip length limits must satisfy 0 < min <= max")


@dataclass(frozen=True, slots=True)
class Trim:
    """Seconds from the region start. ``origin``: ``ai`` (accepted proposal) or ``default``."""

    start_s: float
    end_s: float
    origin: str

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def sentence_spans(words: Sequence[Word]) -> list[tuple[float, float]]:
    """(start, end) of each sentence: a run of words with no pause of ``PAUSE_S`` or more."""
    if not words:
        return []
    spans: list[tuple[float, float]] = []
    start = words[0].start
    for a, b in pairwise(words):
        if b.start - a.end >= PAUSE_S:
            spans.append((start, a.end))
            start = b.start
    spans.append((start, words[-1].end))
    return spans


def _snap_start(t: float, spans: Sequence[tuple[float, float]]) -> float:
    """A cut inside a sentence moves back to its start; one in a pause, to the next sentence."""
    for start, end in spans:
        if start <= t <= end:
            return start if t - start <= SNAP_S else t
        if start > t:
            return start if start - t <= SNAP_S else t
    return t


def _snap_end(t: float, spans: Sequence[tuple[float, float]]) -> float:
    """A cut inside a sentence moves on to its end; one in a pause moves back to the last end."""
    previous: float | None = None
    for start, end in spans:
        if start <= t <= end:
            return end if end - t <= SNAP_S else t
        if start > t:
            break
        previous = end
    return previous if previous is not None and t - previous <= SNAP_S else t


def snapped(
    start: float, end: float, words: Sequence[Word], limits: TrimLimits
) -> tuple[float, float]:
    """Move the cuts to nearby sentence boundaries, never breaking the length limits."""
    spans = sentence_spans(words)
    new_start, new_end = _snap_start(start, spans), _snap_end(end, spans)
    if limits.min_s <= new_end - new_start <= limits.max_s:
        return new_start, new_end
    return start, end


def default_trim(region_s: float, peak_s: float, words: Sequence[Word], limits: TrimLimits) -> Trim:
    """``pre_roll`` before the peak and ``post_roll`` after it, inside the region and the limits."""
    start, end = max(peak_s - limits.pre_roll_s, 0.0), min(peak_s + limits.post_roll_s, region_s)
    start, end = _stretch(start, end, region_s, limits)
    start, end = snapped(start, end, words, limits)
    return Trim(start, min(end, region_s), "default")


def _stretch(start: float, end: float, region_s: float, limits: TrimLimits) -> tuple[float, float]:
    if end - start > limits.max_s:
        end = start + limits.max_s
    if end - start < limits.min_s:
        end = min(start + limits.min_s, region_s)
        start = max(end - limits.min_s, 0.0)
    return start, end


def resolve_trim(
    proposal: tuple[float, float] | None,
    region_s: float,
    peak_s: float,
    words: Sequence[Word],
    limits: TrimLimits,
) -> Trim:
    """The AI's proposal when it lies inside the region, after fitting it to the length limits
    (a cut that is too short grows around its middle, one that is too long stops at the maximum)
    and snapping to sentence boundaries; otherwise the default window around the peak."""
    if proposal is not None:
        start, end = proposal
        if 0.0 <= start < end <= region_s:
            start, end = _fitted(start, end, region_s, limits)
            start, end = snapped(start, end, words, limits)
            return Trim(max(start, 0.0), min(end, region_s), "ai")
    return default_trim(region_s, peak_s, words, limits)


def _fitted(start: float, end: float, region_s: float, limits: TrimLimits) -> tuple[float, float]:
    if end - start > limits.max_s:
        return start, start + limits.max_s
    if end - start < limits.min_s:
        middle = (start + end) / 2
        start = min(max(middle - limits.min_s / 2, 0.0), max(region_s - limits.min_s, 0.0))
        return start, min(start + limits.min_s, region_s)
    return start, end


def slice_transcript(transcript: Transcript, start: float, end: float) -> Transcript:
    """The part of a transcript between ``start`` and ``end``, times counted from ``start``."""

    def inside(word: Word) -> bool:
        return word.end > start and word.start < end

    def moved(word: Word) -> Word:
        return replace(
            word, start=max(word.start - start, 0.0), end=min(word.end - start, end - start)
        )

    words = tuple(moved(w) for w in transcript.words if inside(w))
    lines = tuple(
        line
        for line in (tuple(moved(w) for w in ln if inside(w)) for ln in transcript.lines)
        if line
    )
    return replace(transcript, words=words, lines=lines)
