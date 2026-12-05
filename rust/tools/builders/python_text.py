"""Fixtures for the Python text rules the Rust port copies: which characters ``re`` counts as
``\\w``, which ``str.isprintable`` and ``str.isspace`` accept, and what ``repr`` and ``{x:g}``
print for strings and floats (error messages quote values with ``!r``, and the API returns
those messages).

The character tables cover every code point except the surrogates, which a Rust ``char`` cannot
hold. ``unassigned`` lists the code points this Python's Unicode table does not know yet: the Rust
crate may be on a newer Unicode, so the Rust test skips them (rust/DECISIONS.md, ADR-023).
"""

from __future__ import annotations

import random
import re
import struct
import sys
import unicodedata
from collections.abc import Callable, Iterator

_WORD = re.compile(r"\w")
_SURROGATES = range(0xD800, 0xE000)

STRINGS = [
    "",
    "plain",
    "it's",
    'say "hi"',
    "both ' and \"",
    "back\\slash",
    "tab\tnew\nline\rcr",
    "\x00\x07\x1b\x7f",
    "\x80\x9f\xa0\xad\xff",
    "Việt Nam ơi",
    "zero\u200bwidth",
    "\u2028\u2029\u3000",
    "\ue000 private",
    "\U0001f3ae GTA 6",
    "\U000e0001 tag",
    "\U0010ffff",
    "\u0378 unassigned",
    "https://www.youtube.com/@AnhBaGaming",
]

FLOATS = [
    0.0, -0.0, 1.0, -1.0, 0.5, 0.1, 1 / 3, 2 / 3, 3600.0, 4680.0, 1e-4, 1e-5, 1.5e-5,
    123456789.125, 1e15, 1e16, 1.5e16, 1e22, 1e100, 5e-324, sys.float_info.max,
    sys.float_info.min, float("inf"), float("-inf"), float("nan"), 9007199254740993.0,
    0.30000000000000004, 72000.0, 180.0, -3600.5,
]  # fmt: skip


def _ranges(test: Callable[[str], bool]) -> list[list[int]]:
    return [list(r) for r in _runs(cp for cp in range(sys.maxunicode + 1) if test(chr(cp)))]


def _runs(points: Iterator[int]) -> Iterator[tuple[int, int]]:
    start = end = -2
    for cp in points:
        if cp in _SURROGATES:
            continue
        if cp != end + 1:
            if start >= 0:
                yield start, end
            start = cp
        end = cp
    if start >= 0:
        yield start, end


G_FORMAT = [
    0.0, -0.0, 1.0, 0.1, 0.5, 1.2, 3650.0, 1e6, 0.00001234, 1234567.0, 999999.5, 999999.4, 0.0001,
    0.00009999995, 0.000099999949, 123456.5, 123457.5, 1e-5, 12345678.0, 2.5e-5, 100000.0, 1e100,
    -7.25, float("nan"), float("inf"), float("-inf"),
]  # fmt: skip


def _random_floats(count: int) -> list[float]:
    """Any 64-bit pattern, so the shortest digits are compared far beyond the hand-picked list."""
    rng = random.Random(2026)  # noqa: S311 - test data, not a secret
    return [struct.unpack(">d", rng.getrandbits(64).to_bytes(8, "big"))[0] for _ in range(count)]


def _bits(x: float) -> str:
    return struct.pack(">d", x).hex()


def python_text() -> dict[str, object]:
    return {
        "unicode_version": unicodedata.unidata_version,
        "word": _ranges(lambda c: _WORD.fullmatch(c) is not None),
        "printable": _ranges(str.isprintable),
        "space": _ranges(str.isspace),
        "unassigned": _ranges(lambda c: unicodedata.category(c) == "Cn"),
        "repr": [{"text": s, "repr": repr(s)} for s in STRINGS],
        "float_repr": [{"bits": _bits(x), "repr": repr(x)} for x in FLOATS + _random_floats(500)],
        "format_g": [{"bits": _bits(x), "g": f"{x:g}"} for x in G_FORMAT + _random_floats(300)],
    }
