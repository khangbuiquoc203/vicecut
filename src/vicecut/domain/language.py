"""Lightweight Vietnamese text detection for discovery filtering."""

from __future__ import annotations

import re

# Letters that exist in Vietnamese but not in plain ASCII English text.
_VIETNAMESE_CHARS = re.compile(
    r"[ăâđêôơưàảãạáằẳẵặắầẩẫậấèẻẽẹéềểễệếìỉĩịíòỏõọóồổỗộốờởỡợớùủũụúừửữựứỳỷỹỵý]",
    re.IGNORECASE,
)


def looks_vietnamese(text: str, min_hits: int = 2) -> bool:
    """True if the text contains at least ``min_hits`` Vietnamese-specific letters."""
    return len(_VIETNAMESE_CHARS.findall(text)) >= min_hits


_ENGLISH_WORDS = frozenset(
    [
        "the",
        "you",
        "there",
        "is",
        "are",
        "to",
        "of",
        "and",
        "it",
        "this",
        "that",
        "what",
        "no",
        "one",
        "them",
        "out",
        "for",
        "other",
        "guy",
        "make",
        "room",
        "get",
        "got",
        "go",
        "here",
        "my",
        "your",
        "we",
        "they",
        "he",
        "she",
        "him",
        "her",
        "me",
        "not",
        "do",
        "did",
        "don't",
        "can't",
        "i'm",
        "it's",
        "on",
        "in",
        "with",
        "right",
        "now",
        "just",
        "like",
        "fuck",
        "fucking",
        "shit",
        "man",
        "come",
        "back",
        "up",
        "off",
        "from",
        "have",
        "has",
        "was",
    ]
)


def looks_english(text: str, min_words: int = 4, min_ratio: float = 0.4) -> bool:
    """True for a phrase that is clearly English (e.g. game NPC dialogue in a Vietnamese
    stream): enough words, no Vietnamese-specific letters, many common English words."""
    words = [w.strip(".,!?\"'").lower() for w in text.split()]
    words = [w for w in words if w]
    if len(words) < min_words or _VIETNAMESE_CHARS.search(text):
        return False
    return sum(w in _ENGLISH_WORDS for w in words) / len(words) >= min_ratio
