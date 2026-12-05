"""Deterministic profanity masking for subtitles and post text ("đéo" → "đ**").

This always runs after the AI subtitle review, so a word the model missed (or a model that is
disabled or down) never reaches the screen unmasked. Matching is per syllable, plus a few
multi-syllable phrases whose parts are harmless alone ("đù má", "óc chó").
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence

from vicecut.domain.models import Transcript, Word

DEFAULT_PROFANITY: frozenset[str] = frozenset(
    {
        # Vietnamese
        "địt", "đjt", "đụ", "đéo", "lồn", "cặc", "buồi", "đĩ", "đù", "loz",
        # teencode / abbreviations
        "đm", "đmm", "đcm", "dcm", "dm", "dmm", "vcl", "vkl", "vl", "vcc", "clgt", "cmn",
        "cmm", "cc",
        # English (game audio, streamer code-switching)
        "fuck", "fucking", "fucked", "motherfucker", "motherfucking", "shit", "bitch",
    }
)  # fmt: skip
DEFAULT_PHRASES: tuple[tuple[str, ...], ...] = (
    ("đù", "má"),
    ("đù", "mé"),
    ("chó", "đẻ"),
    ("óc", "chó"),
    ("vãi", "l"),
    ("vãi", "lờ"),
)
_WORD_CHARS = re.compile(r"\w+")


class ProfanityFilter:
    def __init__(self, extra_terms: Iterable[str] = ()) -> None:
        terms = {_key(t) for t in (*DEFAULT_PROFANITY, *extra_terms) if t.strip()}
        self._singles = {t for t in terms if " " not in t}
        extra_phrases = tuple(tuple(t.split()) for t in terms if " " in t)
        self._phrases = DEFAULT_PHRASES + extra_phrases

    def mask_text(self, text: str) -> str:
        pieces = text.split()
        flags = self._flags(pieces)
        return " ".join(mask_piece(p) if f else p for p, f in zip(pieces, flags, strict=True))

    def censor_words(self, words: Sequence[Word]) -> tuple[Word, ...]:
        flags = self._flags([w.text for w in words])
        return tuple(
            Word(mask_piece(w.text), w.start, w.end) if f else w
            for w, f in zip(words, flags, strict=True)
        )

    def censor_transcript(self, transcript: Transcript) -> Transcript:
        lines = tuple(self.censor_words(line) for line in transcript.lines)
        return Transcript(self.censor_words(transcript.words), transcript.language, lines)

    def _flags(self, pieces: Sequence[str]) -> list[bool]:
        keys = [_key(p) for p in pieces]
        flags = [k in self._singles for k in keys]
        for phrase in self._phrases:
            size = len(phrase)
            for i in range(len(keys) - size + 1):
                if tuple(keys[i : i + size]) == phrase:
                    flags[i : i + size] = [True] * size
        return flags


def mask_piece(piece: str) -> str:
    """Keep the first letter and punctuation: "lồn!" → "l**!" (already masked stays as is)."""
    return _WORD_CHARS.sub(lambda m: m.group()[0] + "*" * (len(m.group()) - 1), piece, count=1)


def _key(text: str) -> str:
    """Lower-case NFC syllable without punctuation, for matching."""
    norm = unicodedata.normalize("NFC", text).lower()
    return " ".join("".join(_WORD_CHARS.findall(part)) for part in norm.split())
