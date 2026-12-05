"""Timed transcript lines for the hook writer: what was said when, and where chat exploded.

[00:12.4] anh em ơi cái xe này nó bay thật à
>>> [00:30.0] CHAT BÙNG NỔ Ở ĐÂY <<<
[00:31] user: =)))) bay thật kìa      (chat)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.domain.models import ChatLine, Transcript, Word

SPIKE_MARKER = ">>> [{at}] CHAT BÙNG NỔ Ở ĐÂY <<<"


@dataclass(frozen=True, slots=True)
class SpokenLine:
    start: float
    end: float
    text: str


def spoken_lines(
    transcript: Transcript, max_gap_s: float = 0.6, max_words: int = 12
) -> tuple[SpokenLine, ...]:
    """The reviewer's semantic lines when present, else words grouped by pauses."""
    if transcript.lines:
        return tuple(_line(words) for words in transcript.lines if words)
    groups: list[list[Word]] = []
    for word in transcript.words:
        pause = bool(groups) and word.start - groups[-1][-1].end > max_gap_s
        if not groups or pause or len(groups[-1]) >= max_words:
            groups.append([])
        groups[-1].append(word)
    return tuple(_line(group) for group in groups)


def format_transcript(lines: Sequence[SpokenLine], spike_offset_s: float) -> list[str]:
    """One "[mm:ss.s] text" row per line, with the chat-spike marker at its moment."""
    rows = [f"[{format_timestamp(line.start)}] {line.text}" for line in lines]
    marker = SPIKE_MARKER.format(at=format_timestamp(spike_offset_s))
    position = next((i for i, line in enumerate(lines) if line.start >= spike_offset_s), len(rows))
    rows.insert(position, marker)
    return rows


def format_chat(chat: Sequence[ChatLine]) -> list[str]:
    return [f"[{_minutes_seconds(c.offset_s)}] {c.author}: {c.text}" for c in chat]


def format_timestamp(seconds: float) -> str:
    minutes, rest = divmod(max(0.0, seconds), 60)
    return f"{int(minutes):02d}:{rest:04.1f}"


def _minutes_seconds(seconds: float) -> str:
    minutes, rest = divmod(int(max(0.0, seconds)), 60)
    return f"{minutes:02d}:{rest:02d}"


def _line(words: Sequence[Word]) -> SpokenLine:
    return SpokenLine(words[0].start, words[-1].end, " ".join(w.text for w in words))
