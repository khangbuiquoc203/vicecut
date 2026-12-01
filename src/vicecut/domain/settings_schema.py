"""Metadata for every user setting: limits, units, choices and when a change takes effect.

This table is the single source for validation (``settings_validation``), the API's
``/settings/schema`` and the web form; the UI never re-declares limits or apply levels.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum


class ApplyLevel(IntEnum):
    """Ordered: the highest level among the changes decides what the user must do."""

    IMMEDIATE = 1  # the next clip / tick / candidate uses the new value
    NEW_SESSIONS = 2  # only live sessions started after saving
    ENGINE_RESTART = 3  # needs an engine restart

    @property
    def label(self) -> str:
        return self.name.lower()


class FieldKind(StrEnum):
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    STR = "str"
    TEXT = "text"  # multi-line string
    ENUM = "enum"
    TAGS = "tags"  # list of short strings


@dataclass(frozen=True, slots=True)
class FieldSpec:
    path: str
    kind: FieldKind
    apply: ApplyLevel = ApplyLevel.IMMEDIATE
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    unit: str | None = None
    choices: tuple[str, ...] = ()
    advanced: bool = False
    content_vi: bool = False  # audience content: keep it Vietnamese
    required: bool = False  # strings: must not be blank
    max_length: int = 200  # strings: characters; tags: characters per tag
    max_items: int = 200  # tags
    pattern: str | None = None
    slider: bool = False

    @property
    def section(self) -> str:
        return self.path.split(".", 1)[0]

    @property
    def name(self) -> str:
        return self.path.split(".", 1)[1]
