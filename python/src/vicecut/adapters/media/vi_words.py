"""Vietnamese word segmentation for subtitles (pyvi), so compounds stay on one line and are
highlighted as one unit ("hoảng hồn", not "hoảng" | "hồn")."""

from __future__ import annotations

import logging
import re
import threading
import warnings
from collections.abc import Callable, Sequence
from typing import Protocol

from vicecut.adapters.deps import require
from vicecut.domain.models import Word
from vicecut.domain.subtitles import merge_words

log = logging.getLogger(__name__)
_NON_SYLLABLE = re.compile(r"[\W_]+")


class WordGrouper(Protocol):
    def group(self, words: Sequence[Word]) -> Sequence[Word]: ...


class IdentityGrouper:
    """No segmentation (non-Vietnamese, or disabled in config)."""

    def group(self, words: Sequence[Word]) -> Sequence[Word]:
        return words


class PyviWordGrouper:
    """Segments with pyvi's CRF tokenizer; on any failure keeps the syllables unchanged."""

    def __init__(self) -> None:
        self._tokenize: Callable[[str], str] | None = None
        self._lock = threading.Lock()

    def group(self, words: Sequence[Word]) -> Sequence[Word]:
        if len(words) < 2:
            return words
        try:
            tokenized = self._load()(" ".join(_syllable(w.text) for w in words))
        except Exception as exc:  # pyvi/sklearn raise assorted errors; subtitles must not fail
            log.warning("word segmentation skipped: %s", exc)
            return words
        return merge_words(words, [token.count("_") + 1 for token in tokenized.split()])

    def _load(self) -> Callable[[str], str]:
        with self._lock:
            if self._tokenize is None:
                with warnings.catch_warnings():  # pyvi has invalid escapes (py3.12 warns)
                    warnings.simplefilter("ignore", SyntaxWarning)
                    module = require("pyvi.ViTokenizer", "pyvi")
                self._tokenize = module.ViTokenizer.tokenize
            return self._tokenize


def _syllable(text: str) -> str:
    """One clean token per Whisper word so the segmenter's output aligns 1:1."""
    return _NON_SYLLABLE.sub("", text) or "x"
