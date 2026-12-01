"""Pure helpers that make Vietnamese subtitles read well: normalisation, hallucination
filtering for Whisper output, and merging syllables into words (Vietnamese is monosyllabic:
Whisper returns one "word" per syllable, so "hoảng hồn" arrives as two tokens)."""

from __future__ import annotations

import difflib
import itertools
import re
import unicodedata
from collections.abc import Sequence

from vicecut.domain.models import Word

# Phrases Whisper invents on music/silence in Vietnamese (learned from YouTube outros).
_HALLUCINATION = re.compile(
    r"subscribe|đăng ký kênh|đăng kí kênh|ghiền mì gõ|like và share|bấm chuông"
    r"|cảm ơn (các bạn )?đã (xem|theo dõi)|hẹn gặp lại (các bạn )?(trong|ở)",
)
CLAUSE_END = (".", "!", "?", "…", ",", ";", ":")


def normalize_text(text: str) -> str:
    """NFC (precomposed diacritics, so fonts place tone marks correctly) + single spaces."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def whisper_prompt(hint: str, vocabulary: Sequence[str], max_chars: int = 220) -> str:
    """Short context prompt (channel, title, slang) that biases Whisper's spelling."""
    parts = [normalize_text(hint), ", ".join(normalize_text(v) for v in vocabulary if v.strip())]
    return ". ".join(p for p in parts if p)[:max_chars]


def looks_hallucinated(text: str, prompt: str = "") -> bool:
    """True for empty text, known outro phrases, or Whisper echoing its own prompt."""
    norm = normalize_text(text).lower().strip(" .")
    if not norm or _HALLUCINATION.search(norm):
        return True
    return len(norm) >= 12 and norm in normalize_text(prompt).lower()


def merge_words(
    words: Sequence[Word], group_sizes: Sequence[int], max_gap_s: float = 0.6
) -> tuple[Word, ...]:
    """Join consecutive syllables into words using segmenter group sizes.

    A group is split again where the speaker paused or a clause ended. If the sizes do not
    cover the words exactly (segmenter disagreed with the tokenisation), words are returned
    unchanged: a wrong merge is worse than no merge.
    """
    if sum(group_sizes) != len(words) or any(size < 1 for size in group_sizes):
        return tuple(words)
    merged: list[Word] = []
    index = 0
    for size in group_sizes:
        merged.extend(_join_contiguous(words[index : index + size], max_gap_s))
        index += size
    return tuple(merged)


def _join_contiguous(group: Sequence[Word], max_gap_s: float) -> list[Word]:
    runs: list[list[Word]] = [[group[0]]]
    for prev, word in itertools.pairwise(group):
        if word.start - prev.end > max_gap_s or prev.text.endswith(CLAUSE_END):
            runs.append([word])
        else:
            runs[-1].append(word)
    return [Word(" ".join(w.text for w in run), run[0].start, run[-1].end) for run in runs]


def align_lines(
    words: Sequence[Word], lines: Sequence[str], min_similarity: float = 0.6
) -> tuple[tuple[Word, ...], ...]:
    """Time the reviewer's corrected lines against what Whisper heard.

    The reviewer returns plain text lines (no indices, which small models get wrong); the
    tokens are aligned to the original words with a sequence diff: unchanged words keep their
    exact timestamps, corrected runs are spread over the span of the words they replace, and
    added words sit at the previous word's end. If the correction drifted too far from what
    was said (ratio < ``min_similarity``) nothing is trusted and ``()`` is returned.
    """
    tokens = [(n, token) for n, line in enumerate(lines) for token in normalize_text(line).split()]
    if not words or not tokens:
        return ()
    matcher = difflib.SequenceMatcher(
        None, [_key(w.text) for w in words], [_key(t) for _, t in tokens], autojunk=False
    )
    if matcher.ratio() < min_similarity:
        return ()
    spans = _token_spans(matcher.get_opcodes(), words, [t for _, t in tokens])
    grouped: dict[int, list[Word]] = {}
    for (n, text), (start, end) in zip(tokens, spans, strict=True):
        grouped.setdefault(n, []).append(Word(text, start, end))
    return tuple(tuple(line) for _, line in sorted(grouped.items()))


def retime(tokens: Sequence[str], original: Sequence[Word]) -> tuple[Word, ...]:
    """Give corrected tokens timestamps: 1:1 when the count matches, else spread over the
    original span proportionally to token length (keeps word highlighting in sync)."""
    if len(tokens) == len(original):
        return tuple(Word(t, w.start, w.end) for t, w in zip(tokens, original, strict=True))
    start, end = original[0].start, original[-1].end
    total = sum(len(t) for t in tokens)
    timed: list[Word] = []
    cursor = start
    for token in tokens:
        step = (end - start) * len(token) / total
        timed.append(Word(token, cursor, cursor + step))
        cursor += step
    return tuple(timed)


def _token_spans(
    opcodes: Sequence[tuple[str, int, int, int, int]], words: Sequence[Word], texts: Sequence[str]
) -> list[tuple[float, float]]:
    spans: list[tuple[float, float] | None] = [None] * len(texts)
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            for k in range(j2 - j1):
                spans[j1 + k] = (words[i1 + k].start, words[i1 + k].end)
        elif tag == "replace":
            for k, word in enumerate(retime(texts[j1:j2], words[i1:i2])):
                spans[j1 + k] = (word.start, word.end)
    return _fill_inserted(spans)


def _fill_inserted(spans: Sequence[tuple[float, float] | None]) -> list[tuple[float, float]]:
    """Words the reviewer added get a zero-length slot at the previous word's end."""
    last = next((span[0] for span in spans if span is not None), 0.0)
    filled: list[tuple[float, float]] = []
    for span in spans:
        slot = span if span is not None else (last, last)
        filled.append(slot)
        last = slot[1]
    return filled


def _key(text: str) -> str:
    """Comparison key: lower case without punctuation ("Lên!" == "lên")."""
    return "".join(ch for ch in text.lower() if ch.isalnum() or ch == "*")
