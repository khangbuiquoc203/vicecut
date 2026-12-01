"""Settings domain/application objects → API schemas."""

from __future__ import annotations

from vicecut.adapters.web.settings_schemas import (
    AiCheckOut,
    FieldOut,
    HistoryEntryOut,
    SecretOut,
    SettingChangeOut,
    SettingsOut,
    SettingsSchemaOut,
    SettingsUpdateOut,
)
from vicecut.application.ports import SettingsHistoryEntry
from vicecut.application.use_cases.secrets import SecretStatus
from vicecut.application.use_cases.settings import SettingsUpdate
from vicecut.application.use_cases.settings_tools import AiCheck
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.settings_changes import highest_apply
from vicecut.domain.settings_codec import to_document
from vicecut.domain.settings_fields import SCHEMA, SECTIONS
from vicecut.domain.settings_schema import FieldSpec


def settings_out(settings: AppSettings, ignored: tuple[str, ...]) -> SettingsOut:
    return SettingsOut(
        version=settings.version,
        preset=settings.preset.value,
        values=to_document(settings),
        ignored_config_paths=list(ignored),
    )


def update_out(update: SettingsUpdate, ignored: tuple[str, ...]) -> SettingsUpdateOut:
    level = highest_apply(update.changes)
    changes = [
        SettingChangeOut(path=c.path, old=c.old, new=c.new, apply_level=c.apply.label)
        for c in update.changes
    ]
    return SettingsUpdateOut(
        settings=settings_out(update.settings, ignored),
        changes=changes,
        apply_level=level.label if level else None,
    )


def schema_out() -> SettingsSchemaOut:
    defaults = to_document(AppSettings())
    return SettingsSchemaOut(
        sections=list(SECTIONS), fields=[_field(s, defaults[s.section][s.name]) for s in SCHEMA]
    )


def _field(spec: FieldSpec, default: object) -> FieldOut:
    return FieldOut(
        path=spec.path,
        section=spec.section,
        name=spec.name,
        kind=spec.kind.value,
        apply_level=spec.apply.label,
        default=default,  # type: ignore[arg-type]  # a JSON value from to_document
        minimum=spec.minimum,
        maximum=spec.maximum,
        step=spec.step,
        unit=spec.unit,
        choices=list(spec.choices),
        advanced=spec.advanced,
        content_language="vi" if spec.content_vi else None,
        required=spec.required,
        max_length=spec.max_length,
        max_items=spec.max_items,
        pattern=spec.pattern,
        slider=spec.slider,
    )


def history_out(entry: SettingsHistoryEntry) -> HistoryEntryOut:
    return HistoryEntryOut(
        id=entry.id,
        version=entry.version,
        changed_paths=list(entry.changed_paths),
        created_at=entry.created_at,
    )


def ai_check_out(check: AiCheck) -> AiCheckOut:
    r = check.result
    return AiCheckOut(
        latency_ms=r.latency_ms,
        reply=r.reply,
        model=check.model,
        installed_models=list(r.installed_models),
        model_installed=check.model_installed,
    )


def secret_out(status: SecretStatus) -> SecretOut:
    return SecretOut(
        name=status.name.value,
        is_set=status.is_set,
        source=status.source.value,
        env_var=status.env_var,
        updated_at=status.updated_at,
    )
