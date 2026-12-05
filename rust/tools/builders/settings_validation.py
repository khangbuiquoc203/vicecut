r"""Fixtures for `domain/settings_validation.py`: every check with its code and message
(``{minimum:g}``), Python ``re.fullmatch`` on the real setting patterns (Unicode ``\w``, ``\s``,
``\d``), and lengths in code points."""

from __future__ import annotations

from typing import Any

from vicecut.domain.settings_fields import FIELDS
from vicecut.domain.settings_schema import FieldKind, FieldSpec
from vicecut.domain.settings_validation import field_errors

_REAL = FIELDS
SPECS = [
    FieldSpec("a.int", FieldKind.INT, minimum=1, maximum=50),
    FieldSpec("a.float", FieldKind.FLOAT, minimum=0.1, maximum=3650),
    FieldSpec("a.big", FieldKind.FLOAT, minimum=0.0001, maximum=1e6),
    FieldSpec("a.tiny", FieldKind.FLOAT, minimum=0.00001234, maximum=1234567.0),
    FieldSpec("a.enum", FieldKind.ENUM, choices=("dry_run", "live")),
    FieldSpec("a.req", FieldKind.STR, required=True, max_length=5),
    FieldSpec("a.tags", FieldKind.TAGS, max_items=2, max_length=4),
    _REAL["ai.llm_base_url"],
    _REAL["render.primary_colour"],
    _REAL["notifications.telegram_chat_id"],
]
VALUES: list[Any] = [
    True, False, 0, 1, 50, 51, -3, 0.05, 0.1, 3650.0, 3650.5, 1e7, 0.00001, 1234568.0,
    "dry_run", "live", "Live", "", "  ", "\x1c", "abcde", "abcdef", "ệệệệệ", "ệệệệệệ",
    (), ("a",), ("a", "b", "c"), ("ok", " "), ("abcd",), ("abcde",), ("ệệệệ",),
    "http://localhost:11434", "https://api.example.com/v1", "ftp://x", "https://a b",
    "https://x/\x1c", "https://\x1cx", "https://x/\u3000", "http://", "https://\u0915\u0947/",
    "&H00FFFFFF", "&H00ffffff", "&H00FFFFF", "&H00FFFFFFF", "&H\uff10\uff10FFFFFF",
    "-1001234", "1001234", "-", "", "@vicecut_vn", "@việt", "@", "@a\u0301", "\u0663\u0664",
    "-12a", "@a-b", "@½",
]  # fmt: skip


def _value(value: Any) -> dict[str, object]:
    if isinstance(value, bool):
        return {"bool": value}
    if isinstance(value, int):
        return {"int": value}
    if isinstance(value, float):
        return {"float": value}
    if isinstance(value, str):
        return {"str": value}
    return {"tags": list(value)}


def _spec(spec: FieldSpec) -> dict[str, object]:
    return {
        "path": spec.path, "kind": spec.kind.value, "minimum": spec.minimum,
        "maximum": spec.maximum, "choices": list(spec.choices), "required": spec.required,
        "max_length": spec.max_length, "max_items": spec.max_items, "pattern": spec.pattern,
    }  # fmt: skip


def settings_validation() -> dict[str, object]:
    return {
        "specs": [_spec(s) for s in SPECS],
        "cases": [
            {
                "spec": i,
                "value": _value(v),
                "errors": [[e.path, e.code, e.message] for e in field_errors(s, v)],
            }
            for i, s in enumerate(SPECS)
            for v in VALUES
        ],
    }
