"""The streamer's speech as a moment signal, for videos without a chat replay (uploads).

The whole video's speech is cut into chunks of a few minutes; an AI reads each chunk and picks the
lines worth a clip (a scream, a rage, a joke, a fail), by their number in the chunk (models get
numbers wrong more often than they copy an index). The picked lines become peaks.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.domain.errors import DomainError
from vicecut.domain.signals import SignalPeak
from vicecut.domain.transcript_lines import SpokenLine

MIN_PICK_SCORE = 5  # a pick the AI scores lower is not a moment
_SCALE = range(11)


@dataclass(frozen=True, slots=True)
class SpeechPick:
    """A line the AI picked in a chunk: its number there, a score 0-10 and why."""

    line: int
    score: int
    reason: str

    def __post_init__(self) -> None:
        if self.line < 0 or self.score not in _SCALE:
            raise DomainError(f"bad speech pick: line {self.line}, score {self.score}")


def speech_chunks(lines: Sequence[SpokenLine], chunk_s: float) -> list[tuple[SpokenLine, ...]]:
    """Consecutive lines grouped by ``chunk_s`` windows of the video (0-240 s, 240-480 s…)."""
    chunks: dict[int, list[SpokenLine]] = {}
    for spoken in lines:
        chunks.setdefault(int(spoken.start // chunk_s), []).append(spoken)
    return [tuple(chunks[key]) for key in sorted(chunks)]


def numbered_lines(lines: Sequence[SpokenLine]) -> list[str]:
    """ "#3 [1:02:05] text": the number the AI answers with, the time for its sense of pace."""
    return [f"#{i} [{_clock(spoken.start)}] {spoken.text}" for i, spoken in enumerate(lines)]


def speech_peaks(chunk: Sequence[SpokenLine], picks: Sequence[SpeechPick]) -> list[SignalPeak]:
    """One peak per picked line (the best score when picked twice); unknown lines are ignored."""
    best: dict[int, int] = {}
    for pick in picks:
        if pick.line < len(chunk) and pick.score >= MIN_PICK_SCORE:
            best[pick.line] = max(best.get(pick.line, 0), pick.score)
    return [
        SignalPeak(chunk[index].start, score / 10, {"score": float(score)})
        for index, score in sorted(best.items())
    ]


def _clock(seconds: float) -> str:
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"
