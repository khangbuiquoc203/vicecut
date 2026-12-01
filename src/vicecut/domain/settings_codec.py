"""``AppSettings`` ↔ plain documents (``{section: {field: value}}``) for storage and the API.

Parsing collects every type error with its path before building (and validating) the settings.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from vicecut.domain.app_settings import AppSettings, section_names, with_values
from vicecut.domain.settings_fields import FIELDS, SCHEMA
from vicecut.domain.settings_schema import FieldKind, FieldSpec
from vicecut.domain.settings_validation import InvalidSettingsError, SettingError

if TYPE_CHECKING:
    from _typeshed import DataclassInstance

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
type Document = dict[str, dict[str, JsonValue]]
type Patch = Mapping[str, object]

_TYPE_HINTS = {
    FieldKind.INT: "a whole number",
    FieldKind.FLOAT: "a number",
    FieldKind.BOOL: "true or false",
    FieldKind.TAGS: "a list of text items",
}


def to_document(settings: AppSettings) -> Document:
    document: Document = {name: {} for name in section_names()}
    for spec in SCHEMA:
        value = getattr(settings.section(spec.section), spec.name)
        document[spec.section][spec.name] = list(value) if isinstance(value, tuple) else value
    return document


def merge_patch(document: Document, patch: Patch) -> dict[str, dict[str, object]]:
    """``patch`` replaces whole fields inside the sections it names (section-level merge)."""
    merged: dict[str, dict[str, object]] = {k: dict(v) for k, v in document.items()}
    errors: list[SettingError] = []
    for section, fields in patch.items():
        if section not in merged or not isinstance(fields, Mapping):
            errors.append(SettingError(section, "unknown_section", "is not a settings section"))
            continue
        for name, value in fields.items():
            if f"{section}.{name}" not in FIELDS:
                errors.append(
                    SettingError(f"{section}.{name}", "unknown_field", "is not a setting")
                )
            merged[section][str(name)] = value
    if errors:
        raise InvalidSettingsError(errors)
    return merged


def parse_document(document: Mapping[str, Mapping[str, object]], version: int) -> AppSettings:
    """Missing fields take their defaults (older documents keep working after upgrades)."""
    errors: list[SettingError] = []
    defaults = AppSettings()
    sections: dict[str, object] = {}
    for name in section_names():
        values: dict[str, object] = {}
        for spec in (s for s in SCHEMA if s.section == name):
            raw = document.get(name, {}).get(spec.name, _MISSING)
            if raw is _MISSING:
                continue
            value, error = _convert(spec, raw)
            errors.extend([error] if error else [])
            values[spec.name] = value
        sections[name] = _with_section(defaults, name, values)
    if errors:
        raise InvalidSettingsError(errors)
    return with_values(defaults, {"version": version, **sections})


_MISSING = object()


def _with_section(defaults: AppSettings, name: str, values: Mapping[str, object]) -> object:
    sections: dict[str, DataclassInstance] = {
        "detection": defaults.detection,
        "ai": defaults.ai,
        "render": defaults.render,
        "publishing": defaults.publishing,
        "discovery": defaults.discovery,
        "videos": defaults.videos,
        "live": defaults.live,
        "moments": defaults.moments,
        "notifications": defaults.notifications,
        "storage": defaults.storage,
    }
    return with_values(sections[name], values)


def _convert(spec: FieldSpec, raw: object) -> tuple[object, SettingError | None]:
    if (value := _converted(spec.kind, raw)) is not _MISSING:
        return value, None
    hint = _TYPE_HINTS.get(spec.kind, "text")
    return raw, SettingError(spec.path, "type", f"must be {hint}")


def _converted(kind: FieldKind, raw: object) -> object:
    """The value as the section expects it, or ``_MISSING`` when ``raw`` has the wrong type."""
    if isinstance(raw, bool):
        return raw if kind is FieldKind.BOOL else _MISSING
    if kind is FieldKind.INT and isinstance(raw, int):
        return raw
    if kind is FieldKind.FLOAT and isinstance(raw, int | float):
        return float(raw)
    if kind in (FieldKind.STR, FieldKind.TEXT, FieldKind.ENUM) and isinstance(raw, str):
        return raw
    if kind is FieldKind.TAGS and isinstance(raw, list | tuple) and _all_text(raw):
        return tuple(str(item).strip() for item in raw)
    return _MISSING


def _all_text(items: list[object] | tuple[object, ...]) -> bool:
    return all(isinstance(item, str) for item in items)
