"""Fixtures for `domain/hooks.py` and `domain/models.py`: which hook candidates pass, how a hook
wraps onto two lines (code-point lengths, Python's whitespace), how long it stays on screen,
what it quotes, which candidate each strategy picks, and the checked models (time windows,
verdicts, transcript text) with their exact messages."""

from __future__ import annotations

import random
import struct
from collections.abc import Callable

from vicecut.domain.errors import DomainError
from vicecut.domain.hooks import (
    HookCandidate,
    HookKind,
    HookStrategy,
    choose_hook,
    hook_display_seconds,
    quoted_part,
    wrap_hook,
)
from vicecut.domain.models import TimeWindow, Transcript, Verdict, Word

NAN, INF = float("nan"), float("inf")
CANDIDATES = [
    ("Hay", "creative", None, 0.0), ("   ", "creative", None, 0.0),
    ("\x1c\u3000", "creative", None, 1.0), ("Hay", "creative", None, 10.0),
    ("Hay", "creative", None, 10.000001), ("Hay", "creative", None, -0.0),
    ("Hay", "creative", None, -1e-9), ("Hay", "creative", None, NAN),
    ("Hay", "creative", None, INF), ('"ủa"', "quote", None, 5.0), ('"ủa"', "quote", "  ", 5.0),
    ('"ủa"', "quote", "ủa", 5.0), ('"ủa"', "quote", "\u2028", 5.0), ("Hay", "creative", "", 2.5),
]  # fmt: skip
WRAP_TEXTS = [
    "Ủa xe tôi đâu", 'Khi xe vừa bay lên trời: "ủa xe tôi đâu"',
    "Xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee bay",
    "một hai ba bốn năm sáu bảy tám chín mười", "Pha này, quá đỉnh! Anh em ơi", "a b c",
    "  khoảng   trắng\tlạ\u3000giữa\x1ccác  từ  ", "Thôi rồi 🚗💥 xe nổ tung luôn anh em",
    "Quý khách tự đi bộ nhé 🚶‍♂️ haha", "“Ủa” “xe” “đâu” “rồi” “anh” “em”", "ab… cd: ef? gh!",
    "Một câu rất dài không có dấu câu nào để ngắt dòng cả nên phải cân bằng", "x",
    "ơi! a rồi trời? em.", "đâu rồi dddd bay… bb",  # pause bonus, a lone last word
    "e\u0301 e\u0301 e\u0301 e\u0301 e\u0301 e\u0301 e\u0301", "",
]  # fmt: skip
WIDTHS = [0, 1, 5, 10, 18, 22, 28, 40, 100]
TIMINGS = [(2.5, 15.0, 4.0), (1.0, 10.0, 6.0), (3.0, 0.5, 2.0), (2.5, 0.0, 4.0), (2.5, NAN, 4.0),
           (2.5, INF, 4.0), (2.5, -10.0, 4.0), (NAN, 15.0, 4.0)]  # fmt: skip
QUOTED = [
    'Khi xe bay: "ủa xe tôi đâu"', "Khi xe bay: “ủa xe tôi đâu”", "POV: xe bay", '""', '"a"',
    '"a" và "b"', "“a\"", '"a”', '"dòng\nmới"', '"" "x"', "“”“", '"', "\"a\nb\" \"c\"", "”a“",
]  # fmt: skip
WINDOWS = [
    (0.0, 1.0), (10.0, 5.0), (0.0, 500.0), (-1.0, 5.0), (0.0, 180.0), (0.0, 180.0000001),
    (1.0, 181.25), (1.0, 181.35), (0.0, 180.05), (0.0, 180.15), (0.0, 0.0), (0.0, NAN), (NAN, 5.0),
    (0.0, INF), (-INF, 5.0), (3600.5, 3700.25), (0.1, 0.30000000000000004), (-0.0, 1.0), (1.0, 2.0),
]  # fmt: skip
WORDS = [
    [" anh ", "em\x1c", "", "ơi"], [], ["  "], ["\u3000x\u3000", "y"], ["a b", " c"], ["", "x", ""],
]  # fmt: skip
SCORES = [-1, 0, 5, 10, 11]


def _bits(x: float) -> str:
    return struct.pack(">d", x).hex()


def _answer(call: Callable[[], object]) -> dict[str, object]:
    try:
        return {"ok": call()}
    except DomainError as error:
        return {"error": str(error)}
    except ZeroDivisionError:
        return {"zero_division": True}


def _candidate(text: str, kind: str, source: str | None, score: float) -> HookCandidate:
    return HookCandidate(text, HookKind(kind), source_quote=source, humor_score=score)


def _choices(count: int) -> list[dict[str, object]]:
    rng = random.Random(2026)  # noqa: S311 - test data, not a secret
    cases = []
    for _ in range(count):
        size = rng.randrange(0, 6)
        drawn = [(rng.choice(["quote", "creative"]), rng.choice([0, 3, 5, 6, 6.5, 7, 7.5, 8, 10]))
                 for _ in range(size)]  # fmt: skip
        pool = [_candidate(f"h{i}", k, "q", float(s)) for i, (k, s) in enumerate(drawn)]
        picks = {}
        for strategy in HookStrategy:
            picks[strategy.value] = _answer(
                lambda st=strategy, pool=pool: pool.index(choose_hook(pool, st))
            )
        cases.append({"candidates": [[k, float(s)] for k, s in drawn], "picks": picks})
    return cases


def _window(start: float, end: float) -> object:
    return _bits(TimeWindow(start, end).duration)


def _valid_windows() -> list[TimeWindow]:
    found = []
    for start, end in WINDOWS:
        try:
            found.append(TimeWindow(start, end))
        except DomainError:
            continue
    return found


def hooks() -> dict[str, object]:
    valid = _valid_windows()
    return {
        "candidates": [
            {"text": t, "kind": k, "source": s, "score": _bits(x)}
            | _answer(lambda t=t, k=k, s=s, x=x: _candidate(t, k, s, x) is not None)
            for t, k, s, x in CANDIDATES
        ],
        "wraps": [
            {"text": t, "width": w, "lines": list(wrap_hook(t, w))}
            for t in WRAP_TEXTS
            for w in WIDTHS
        ],
        "display": [
            {"text": t, "timing": [_bits(v) for v in timing]}
            | _answer(lambda t=t, timing=timing: _bits(hook_display_seconds(t, *timing)))
            for t in [*WRAP_TEXTS[:6], "x" * 45, "x" * 200]
            for timing in TIMINGS
        ],
        "quoted": [{"text": t, "part": quoted_part(t)} for t in QUOTED],
        "choices": _choices(300),
        "windows": [
            {"start": _bits(s), "end": _bits(e)} | _answer(lambda s=s, e=e: _window(s, e))
            for s, e in WINDOWS
        ],
        "overlaps": [[a.overlaps(b) for b in valid] for a in valid],
        "transcripts": [
            {"words": w, "text": Transcript(tuple(Word(x, 0.0, 0.1) for x in w), "vi").text}
            for w in WORDS
        ],
        "verdicts": [
            {"score": s} | _answer(lambda s=s: Verdict(s, "", "", (), "", "").is_publishable(7))
            for s in SCORES
        ],
    }
