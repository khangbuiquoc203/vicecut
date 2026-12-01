"""API schemas for Settings, secrets and the check/preview tools."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, JsonValue

SettingsValues = dict[str, dict[str, JsonValue]]


class SettingsOut(BaseModel):
    version: int
    preset: str = Field(description="cautious | balanced | aggressive | custom (derived)")
    values: SettingsValues
    ignored_config_paths: list[str] = Field(
        description="config.toml values that differ from these settings and are ignored"
    )


class SettingChangeOut(BaseModel):
    path: str
    old: JsonValue
    new: JsonValue
    apply_level: str


class SettingsUpdateOut(BaseModel):
    settings: SettingsOut
    changes: list[SettingChangeOut]
    apply_level: str | None = Field(description="Highest apply level among the changes")


class FieldOut(BaseModel):
    path: str
    section: str
    name: str
    kind: str
    apply_level: str
    default: JsonValue
    minimum: float | None
    maximum: float | None
    step: float | None
    unit: str | None
    choices: list[str]
    advanced: bool
    content_language: str | None = Field(description="'vi' for audience content")
    required: bool
    max_length: int
    max_items: int
    pattern: str | None
    slider: bool


class SettingsSchemaOut(BaseModel):
    sections: list[str]
    fields: list[FieldOut]


class PresetOut(BaseModel):
    name: str
    values: dict[str, float]


class PresetIn(BaseModel):
    preset: str


class HistoryEntryOut(BaseModel):
    id: int
    version: int
    changed_paths: list[str]
    created_at: datetime


class DraftIn(BaseModel):
    """Unsaved values (same shape as PATCH) the tool runs on, on top of the saved settings."""

    draft: SettingsValues = Field(default_factory=dict)


class AiCheckOut(BaseModel):
    latency_ms: int
    reply: str
    model: str
    installed_models: list[str]
    model_installed: bool | None = Field(description="None when the server lists no models")


class CaptionPreviewOut(BaseModel):
    caption: str


class SecretOut(BaseModel):
    name: str
    is_set: bool
    source: str = Field(description="environment | vault | none")
    env_var: str
    updated_at: datetime | None


class SecretIn(BaseModel):
    value: str = Field(min_length=1, max_length=4096)


class SystemFactOut(BaseModel):
    key: str
    value: str
