"""Hard rules every hook must pass before it can be rendered.

The model output is untrusted: links, mentions, hashtags, prompt-injection echoes and quotes
the streamer never said are rejected here, deterministically.
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace

from vicecut.domain.errors import HookRejectedError
from vicecut.domain.hooks import HookCandidate, HookKind, wrap_hook
from vicecut.domain.models import Transcript

_LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|vn|net|org|io|gg|tv)\b", re.IGNORECASE)
_MENTION = re.compile(r"(?<!\w)@\w")
_HASHTAG = re.compile(r"(?<!\w)#\w")
_INJECTION = re.compile(
    r"bỏ qua (?:các |mọi |toàn bộ )?(?:hướng dẫn|chỉ dẫn|lệnh|quy tắc)"
    r"|ignore (?:all|previous|the above)|system prompt|prompt hệ thống",
    re.IGNORECASE,
)
_EMOJI_CHAR = (
    "["
    "\U0001f000-\U0001faff"  # emoji & pictographs
    "☀-➿"  # misc symbols, dingbats
    "⬀-⯿"  # arrows, stars
    "]"
)
# One visible emoji: a base, optional variation selector, and any zero-width-joined parts
# ("🚶‍♂️" = walker + ZWJ + male sign + VS16 counts as one).
_EMOJI = re.compile(f"{_EMOJI_CHAR}️?(?:‍{_EMOJI_CHAR}️?)*")
_WORD = re.compile(r"\w+")
_CAPS_RATIO = 0.7  # share of upper-case letters that counts as shouting
_CAPS_MIN_LETTERS = 8
ECHO_SHARE = 0.6  # share of a hook's words that one chat message may supply
# Letters run into digits: a chat code ("k2", "no1") the model copies without knowing its meaning.
_CHAT_CODE = re.compile(r"(?<!\w)[^\W\d_]+\d+\w*")
_LAUGH_GLUED = re.compile(r"(?<=[^\s=])(=\)+)$")
_QUOTE_MARKS = '"“”'
_TAIL = re.compile(rf"\s*(=\)+|{_EMOJI.pattern})$")  # a laugh or an emoji ending the hook
_MAX_REPEAT_SHARE = 0.5  # one word at most half of a hook (of 4 words or more)
_REPEAT_MIN_WORDS = 4


@dataclass(frozen=True, slots=True)
class HookPolicy:
    max_chars: int = 55
    max_chars_per_line: int = 28
    banned_terms: tuple[str, ...] = ()
    min_quote_similarity: float = 0.8

    def check(self, candidate: HookCandidate, transcript: Transcript) -> HookCandidate:
        """Normalised candidate (with the quote start time), or ``HookRejectedError``."""
        text = _normalise(candidate.text)
        if candidate.kind is HookKind.QUOTE:
            text = _in_quotation_marks(text)
        self._check_shape(text)
        _check_content(text)
        _check_words(text)
        self._check_banned(text)
        if candidate.kind is HookKind.QUOTE:
            start = locate_quote(
                candidate.source_quote or "", transcript, self.min_quote_similarity
            )
            return replace(candidate, text=text, quote_start_s=start)
        return replace(candidate, text=text)

    def _check_shape(self, text: str) -> None:
        if len(text) > self.max_chars:
            raise HookRejectedError(f"too long ({len(text)} > {self.max_chars} chars)")
        if any(
            len(line) > self.max_chars_per_line for line in wrap_hook(text, self.max_chars_per_line)
        ):
            raise HookRejectedError("too long for two balanced lines")

    def _check_banned(self, text: str) -> None:
        lower = text.lower()
        for term in self.banned_terms:
            if re.search(rf"(?<!\w){re.escape(term.lower())}(?!\w)", lower):
                raise HookRejectedError(f"banned term: {term}")


def locate_quote(quote: str, transcript: Transcript, min_similarity: float) -> float:
    """Start time of the transcript passage the quote comes from. Matching ignores case,
    diacritics and punctuation (Whisper mishears), but the words must be ≥ ``min_similarity``
    alike, so an invented line is rejected."""
    wanted = fold_tokens(quote)
    spoken = [(token, w.start) for w in transcript.words for token in fold_tokens(w.text)]
    best, start = 0.0, 0.0
    for size in {max(1, len(wanted) - 1), len(wanted), len(wanted) + 1}:
        for i in range(len(spoken) - size + 1):
            window = [token for token, _ in spoken[i : i + size]]
            ratio = difflib.SequenceMatcher(None, wanted, window).ratio()
            if ratio > best:
                best, start = ratio, spoken[i][1]
    if not wanted or best < min_similarity:
        raise HookRejectedError(f"quote not in transcript (similarity {best:.2f})")
    return start


def fold_tokens(text: str) -> list[str]:
    """Lower-case words without diacritics or punctuation: "Ủa, ĐƯỜNG?" → ["ua", "duong"]."""
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    bare = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return _WORD.findall(bare)


def _normalise(text: str) -> str:
    """Single spaces; the sentence starts upper-case (after any opening quotation mark), unless
    it starts with a number ("10 năm…" stays as is)."""
    text = _LAUGH_GLUED.sub(r" \1", " ".join(text.split()))
    for i, ch in enumerate(text):
        if ch.isalnum():
            return text[:i] + ch.upper() + text[i + 1 :] if ch.isalpha() else text
    return text


def echoes_one_viewer(text: str, chat: Sequence[str]) -> bool:
    """The hook is mostly one viewer's message, said by nobody else ("Khối phân lớn thật mà" from
    "khối phân lớn", 2026-11-28): one person's words are not what the audience reacted to."""
    words = fold_tokens(text)
    if not words:
        return False
    echoed = [
        said
        for said in (fold_tokens(message) for message in chat)
        if said and set(said) <= set(words) and len(said) / len(words) >= ECHO_SHARE
    ]
    return len(echoed) == 1


def _in_quotation_marks(text: str) -> str:
    """A quote shows as one: the words in quotation marks, a laugh or an emoji after them."""
    if any(mark in text for mark in _QUOTE_MARKS):
        return text
    tail = _TAIL.search(text)
    words = text[: tail.start()] if tail else text
    return f'"{words}"' + (f" {tail.group(0).strip()}" if tail else "")


def _check_words(text: str) -> None:
    if _CHAT_CODE.search(text):
        raise HookRejectedError("chat code (letters run into digits)")
    words = fold_tokens(text)
    if len(words) >= _REPEAT_MIN_WORDS:
        most = max(words.count(word) for word in set(words))
        if most / len(words) > _MAX_REPEAT_SHARE:
            raise HookRejectedError("repeats one word over and over")


def _check_content(text: str) -> None:
    if not any(ch.isalpha() for ch in text):
        raise HookRejectedError("no words")
    rules = (
        (_LINK, "link"),
        (_MENTION, "mention"),
        (_HASHTAG, "hashtag"),
        (_INJECTION, "injection"),
    )
    for pattern, reason in rules:
        if pattern.search(text):
            raise HookRejectedError(reason)
    emoji = _EMOJI.findall(text)
    if len(emoji) > 1 or (emoji and not text.rstrip().endswith(emoji[0])):
        raise HookRejectedError("emoji: at most one, at the end")
    letters = [ch for ch in text if ch.isalpha()]
    upper = sum(ch.isupper() for ch in letters)
    if len(letters) >= _CAPS_MIN_LETTERS and upper / len(letters) > _CAPS_RATIO:
        raise HookRejectedError("caps: do not shout in capitals")
