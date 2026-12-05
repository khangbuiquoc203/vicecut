"""Turns a spike and the chat around it into a 0..1 chat score."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.domain.models import ChatMessage
from vicecut.domain.spike import Spike

DEFAULT_HYPE_TERMS: tuple[str, ...] = (
    "vãi",
    "vl",
    "vcl",
    "đỉnh",
    "kkk",
    "=))",
    ":))",
    "haha",
    "hahaha",
    "clip",
    "ối",
    "trời ơi",
    "gg",
    "ảo",
    "cứu",
    "xỉu",
    "toang",
    "căng",
    "pro",
    "omg",
    "wtf",
    "lmao",
    "???",
    "!!!",
    "đỉnh cao",
    "huyền thoại",
    "quá hay",
)


@dataclass(frozen=True, slots=True)
class ScoringConfig:
    hype_terms: tuple[str, ...] = DEFAULT_HYPE_TERMS
    weight_ratio: float = 0.5
    weight_hype: float = 0.35
    weight_paid: float = 0.15
    min_chat_score: float = 0.45
    sample_size: int = 40


@dataclass(frozen=True, slots=True)
class ChatScore:
    value: float
    breakdown: dict[str, float]

    def passes(self, config: ScoringConfig) -> bool:
        return self.value >= config.min_chat_score


def score_chat(spike: Spike, messages: Sequence[ChatMessage], config: ScoringConfig) -> ChatScore:
    """Combine spike strength, hype-word density and paid messages into one score."""
    ratio_part = _clamp((spike.ratio - 1.0) / 4.0)
    hype_part = _clamp(hype_density(messages, config.hype_terms) / 0.5)
    paid_part = _clamp(sum(1 for m in messages if m.is_paid) / 3.0)
    value = (
        config.weight_ratio * ratio_part
        + config.weight_hype * hype_part
        + config.weight_paid * paid_part
    )
    breakdown = {"ratio": ratio_part, "hype": hype_part, "paid": paid_part}
    return ChatScore(value=round(_clamp(value), 4), breakdown=breakdown)


def hype_density(messages: Sequence[ChatMessage], terms: Sequence[str]) -> float:
    """Fraction of messages that contain at least one hype term (case-insensitive)."""
    if not messages:
        return 0.0
    lowered = tuple(term.lower() for term in terms)
    hits = sum(1 for m in messages if _contains_any(m.text.lower(), lowered))
    return hits / len(messages)


def sample_chat(messages: Sequence[ChatMessage], size: int) -> tuple[str, ...]:
    """Evenly spaced sample of message texts, so the judge sees the whole reaction."""
    return tuple(m.text for m in sample_messages(messages, size))


def sample_messages(messages: Sequence[ChatMessage], size: int) -> tuple[ChatMessage, ...]:
    """Evenly spaced sample of messages (keeps their timing)."""
    if len(messages) <= size:
        return tuple(messages)
    step = len(messages) / size
    return tuple(messages[int(i * step)] for i in range(size))


def _contains_any(text: str, terms: Sequence[str]) -> bool:
    return any(term in text for term in terms)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))
