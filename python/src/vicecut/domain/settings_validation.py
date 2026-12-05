"""Per-field checks driven by ``settings_schema``; every problem is reported, not just the first."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.domain.errors import DomainError
from vicecut.domain.settings_schema import FieldKind, FieldSpec


@dataclass(frozen=True, slots=True)
class SettingError:
    """``path`` is ``<section>.<field>`` (or ``<section>`` / ``version``) so the UI can place it."""

    path: str
    code: str
    message: str


class InvalidSettingsError(DomainError):
    def __init__(self, errors: Sequence[SettingError]) -> None:
        super().__init__("; ".join(f"{e.path}: {e.message}" for e in errors))
        self.errors = tuple(errors)


def field_errors(spec: FieldSpec, value: object) -> list[SettingError]:
    """Range / length / format / choice checks for a value already of the right type."""
    if isinstance(value, bool):
        return []
    if isinstance(value, int | float):
        return _number_errors(spec, value)
    if isinstance(value, str):
        return _text_errors(spec, value)
    if isinstance(value, tuple):
        return _tags_errors(spec, tuple(str(item) for item in value))
    return [SettingError(spec.path, "type", "unsupported value")]  # pragma: no cover


def _number_errors(spec: FieldSpec, value: float) -> list[SettingError]:
    if spec.minimum is not None and value < spec.minimum:
        return [SettingError(spec.path, "too_small", f"must be at least {spec.minimum:g}")]
    if spec.maximum is not None and value > spec.maximum:
        return [SettingError(spec.path, "too_large", f"must be at most {spec.maximum:g}")]
    return []


def _text_errors(spec: FieldSpec, value: str) -> list[SettingError]:
    if spec.kind is FieldKind.ENUM and value not in spec.choices:
        return [
            SettingError(spec.path, "invalid_choice", f"must be one of {', '.join(spec.choices)}")
        ]
    if spec.required and not value.strip():
        return [SettingError(spec.path, "required", "is required")]
    if len(value) > spec.max_length:
        return [
            SettingError(spec.path, "too_long", f"must be at most {spec.max_length} characters")
        ]
    if spec.pattern is not None and not re.fullmatch(spec.pattern, value):
        return [SettingError(spec.path, "invalid_format", "has an invalid format")]
    return []


def _tags_errors(spec: FieldSpec, items: tuple[str, ...]) -> list[SettingError]:
    if len(items) > spec.max_items:
        return [SettingError(spec.path, "too_many", f"at most {spec.max_items} items")]
    if any(not item.strip() for item in items):
        return [SettingError(spec.path, "blank_item", "items must not be blank")]
    if any(len(item) > spec.max_length for item in items):
        message = f"each item must be at most {spec.max_length} characters"
        return [SettingError(spec.path, "item_too_long", message)]
    return []
