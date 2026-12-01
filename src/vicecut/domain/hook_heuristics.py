"""Picking a hook without any AI: the streamer's line just before the chat exploded.

Viewers react a few seconds after the funny thing, so the punchline sits in the last seconds
before the spike. Short exclamations and lines the chat repeats back are preferred.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.domain.errors import NoHookCandidateError
from vicecut.domain.models import ChatLine
from vicecut.domain.transcript_lines import SpokenLine

DEFAULT_HYPE_TERMS = (
    "ối", "trời", "vãi", "ủa", "ơ", "úi", "á", "đù", "chết", "kìa", "gì", "cứu", "what",
)  # fmt: skip
_TOKEN = re.compile(r"\w+")
_REPEAT_OVERLAP = 0.6  # share of a chat message's words found in the line = "chat repeats it"


@dataclass(frozen=True, slots=True)
class QuoteHeuristic:
    window_s: float = 8.0
    min_words: int = 3
    max_words: int = 12
    hype_terms: tuple[str, ...] = DEFAULT_HYPE_TERMS

    def pick(
        self, lines: Sequence[SpokenLine], chat: Sequence[ChatLine], spike_offset_s: float
    ) -> SpokenLine:
        pool = self._pool(lines, spike_offset_s)
        if not pool:
            raise NoHookCandidateError("no transcript line to quote")
        return max(pool, key=lambda line: (self._score(line, chat), line.start))

    def _pool(self, lines: Sequence[SpokenLine], spike: float) -> list[SpokenLine]:
        """Lines in the window before the spike; else the last ``window_s`` of speech before
        it; else anything."""
        in_window = [ln for ln in lines if spike - self.window_s <= ln.start <= spike]
        if in_window:
            return in_window
        before = [ln for ln in lines if ln.start <= spike]
        if before:
            last = before[-1].start
            return [ln for ln in before if ln.start >= last - self.window_s]
        return list(lines)

    def _score(self, line: SpokenLine, chat: Sequence[ChatLine]) -> int:
        tokens = _tokens(line.text)
        short = 2 if self.min_words <= len(tokens) <= self.max_words else 0
        hype = 2 * min(2, sum(term in tokens for term in self.hype_terms))
        return short + hype + _repeats(tokens, chat)


def quote_hook_text(text: str, max_chars: int) -> str:
    """The line in quotation marks, first letter capitalised, cut at a word with "…" if long."""
    words = text.split()
    words[0] = words[0][:1].upper() + words[0][1:]
    full = f'"{" ".join(words)}"'
    if len(full) <= max_chars:
        return full
    kept: list[str] = []
    for word in words:
        if len(f'"{" ".join([*kept, word])}…"') > max_chars:
            break
        kept.append(word)
    return f'"{" ".join(kept)}…"'


def _repeats(tokens: list[str], chat: Sequence[ChatLine]) -> int:
    """How many chat messages echo the line (most of their words appear in it)."""
    count = 0
    for message in chat:
        said = _tokens(message.text)
        if len(said) >= 2 and sum(t in tokens for t in said) / len(said) >= _REPEAT_OVERLAP:
            count += 1
    return count


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())
