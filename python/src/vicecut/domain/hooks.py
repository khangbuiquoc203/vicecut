"""The on-screen hook title shown in the first seconds of a clip.

A hook is either a verbatim QUOTE of the streamer's funniest line or a CREATIVE title written
from the whole moment. Several candidates are generated, checked by ``HookPolicy`` and the best
one is chosen here according to a ``HookStrategy``.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from vicecut.domain.errors import DomainError, NoHookCandidateError

_QUOTED = re.compile(r"[\"“](.+?)[\"”]")
_BREAK_AFTER = (",", ".", "!", "?", "…", ":", "”", '"')
_PUNCTUATION_BONUS = 6  # characters of imbalance worth paying to break at a natural pause


class HookKind(StrEnum):
    QUOTE = "quote"
    CREATIVE = "creative"


class HookStrategy(StrEnum):
    AUTO = "auto"  # the funniest candidate
    QUOTE_FIRST = "quote_first"  # a quote unless a creative title is clearly (> 1 point) funnier
    CREATIVE = "creative"  # creative titles only (quotes if nothing else is left)


@dataclass(frozen=True, slots=True)
class HookCandidate:
    text: str
    kind: HookKind
    source_quote: str | None = None
    quote_start_s: float | None = None
    humor_score: float = 0.0
    reason: str = ""

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise DomainError("hook text is empty")
        if not 0 <= self.humor_score <= 10:
            raise DomainError(f"humor_score out of range: {self.humor_score}")
        if self.kind is HookKind.QUOTE and not (self.source_quote or "").strip():
            raise DomainError("a QUOTE hook needs its source_quote")

    def with_score(self, score: float, reason: str) -> HookCandidate:
        return replace(self, humor_score=score, reason=reason)


@dataclass(frozen=True, slots=True)
class HookDecision:
    """The chosen hook plus everything considered, for logs and the evaluation report."""

    chosen: HookCandidate
    candidates: tuple[HookCandidate, ...]
    rejected: tuple[tuple[str, str], ...] = ()  # (text, reason)


def choose_hook(candidates: Sequence[HookCandidate], strategy: HookStrategy) -> HookCandidate:
    if not candidates:
        raise NoHookCandidateError("no hook candidate to choose from")
    quotes = [c for c in candidates if c.kind is HookKind.QUOTE]
    creatives = [c for c in candidates if c.kind is HookKind.CREATIVE]
    if strategy is HookStrategy.CREATIVE and creatives:
        return _funniest(creatives)
    if strategy is HookStrategy.QUOTE_FIRST and quotes:
        best_quote = _funniest(quotes)
        if not creatives or _funniest(creatives).humor_score - best_quote.humor_score <= 1:
            return best_quote
    return _funniest(candidates)


def wrap_hook(text: str, max_chars_per_line: int) -> tuple[str, ...]:
    """At most two balanced lines, preferably split after punctuation, never leaving a single
    word alone on the second line (a text that cannot be split that way stays on one line)."""
    words = text.split()
    if len(text) <= max_chars_per_line or len(words) < 3:
        return (text,)

    def cost(i: int) -> int:
        first, second = " ".join(words[:i]), " ".join(words[i:])
        bonus = _PUNCTUATION_BONUS if words[i - 1].endswith(_BREAK_AFTER) else 0
        return max(len(first), len(second)) - bonus

    best = min(range(1, len(words) - 1), key=cost)
    return (" ".join(words[:best]), " ".join(words[best:]))


def hook_display_seconds(
    text: str, minimum: float = 2.5, chars_per_second: float = 15.0, maximum: float = 4.0
) -> float:
    """Long enough to read the whole hook, never shorter than ``minimum`` or longer than
    ``maximum``."""
    return min(max(minimum, len(text) / chars_per_second), maximum)


def quoted_part(text: str) -> str:
    """The text between the first pair of quotation marks ("" when the hook quotes nothing)."""
    match = _QUOTED.search(text)
    return match.group(1) if match else ""


def _funniest(candidates: Sequence[HookCandidate]) -> HookCandidate:
    return max(candidates, key=lambda c: c.humor_score)  # first one wins a tie
