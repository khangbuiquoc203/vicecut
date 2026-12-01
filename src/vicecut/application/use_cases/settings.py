"""Use case: user settings edited on the web, versioned with optimistic locking.

Every save validates the whole settings (fields, cross rules, secrets they need), stores a new
version (compare-and-swap), updates the live snapshot the engine reads and announces
``settings.changed`` with the changed paths and the highest apply level.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace

from vicecut.application.events import settings_changed
from vicecut.application.ports import (
    Clock,
    EventPublisher,
    SettingsHistoryEntry,
    SettingsRepository,
)
from vicecut.application.settings_runtime import SettingsHolder
from vicecut.application.use_cases.secrets import SecretService
from vicecut.domain.app_settings import AppSettings, SensitivityPreset, StaleSettingsError
from vicecut.domain.errors import DomainError
from vicecut.domain.settings_changes import (
    SettingChange,
    diff,
    highest_apply,
    missing_secret_errors,
)
from vicecut.domain.settings_codec import Patch, merge_patch, parse_document, to_document
from vicecut.domain.settings_validation import InvalidSettingsError

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SettingsServiceDeps:
    repository: SettingsRepository
    holder: SettingsHolder
    secrets: SecretService
    events: EventPublisher
    clock: Clock


@dataclass(frozen=True, slots=True)
class SettingsUpdate:
    settings: AppSettings
    changes: tuple[SettingChange, ...]


@dataclass(frozen=True, slots=True)
class SettingsStartup:
    imported: bool
    ignored_config_paths: tuple[str, ...]  # config.toml values that differ from the DB


class SettingsService:
    def __init__(self, deps: SettingsServiceDeps) -> None:
        self._deps = deps
        self._from_config: AppSettings | None = None

    def initialize(self, from_config: AppSettings) -> SettingsStartup:
        """First run: import ``config.toml``'s values. Later runs: the DB wins (idempotent)."""
        repository = self._deps.repository
        imported = not repository.exists()
        if imported:
            repository.create(from_config.with_version(1), self._deps.clock.now())
        self._from_config = from_config
        self._deps.holder.replace(repository.load())
        ignored = self.ignored_config_paths
        if ignored:
            log.warning(
                "settings are managed in Studio; config.toml values ignored for: %s",
                ", ".join(ignored),
            )
        return SettingsStartup(imported, ignored)

    @property
    def ignored_config_paths(self) -> tuple[str, ...]:
        """config.toml values that differ from the current settings (and are ignored)."""
        if self._from_config is None:
            return ()
        return tuple(c.path for c in diff(self._deps.holder.current(), self._from_config))

    def get(self) -> AppSettings:
        return self._deps.holder.current()

    def update(self, patch: Patch, expected_version: int) -> SettingsUpdate:
        current = self._checked(expected_version)
        document = merge_patch(to_document(current), patch)
        return self._save(current, parse_document(document, current.version))

    def apply_preset(self, preset: SensitivityPreset, expected_version: int) -> SettingsUpdate:
        current = self._checked(expected_version)
        return self._save(current, current.with_preset(preset))

    def reset_section(self, section: str, expected_version: int) -> SettingsUpdate:
        current = self._checked(expected_version)
        if section not in to_document(current):
            raise DomainError(f"unknown settings section: {section}")
        defaults = to_document(AppSettings())[section]
        return self._save(
            current, parse_document({**to_document(current), section: defaults}, current.version)
        )

    def history(self, limit: int) -> Sequence[SettingsHistoryEntry]:
        return self._deps.repository.history(limit)

    def revert(self, entry_id: int, expected_version: int) -> SettingsUpdate:
        current = self._checked(expected_version)
        entry = self._deps.repository.history_entry(entry_id)
        return self._save(current, replace(entry.settings, version=current.version))

    def _checked(self, expected_version: int) -> AppSettings:
        current = self._deps.holder.current()
        if expected_version != current.version:
            raise StaleSettingsError(
                f"settings are at version {current.version}, not {expected_version}"
            )
        return current

    def _save(self, current: AppSettings, proposed: AppSettings) -> SettingsUpdate:
        changes = diff(current, proposed)
        if not changes:
            return SettingsUpdate(current, ())
        errors = missing_secret_errors(proposed, self._deps.secrets.available())
        if errors:
            raise InvalidSettingsError(errors)
        saved = proposed.with_version(current.version + 1)
        paths = tuple(c.path for c in changes)
        self._deps.repository.save(saved, current.version, paths)
        self._deps.holder.replace(saved)
        level = highest_apply(changes)
        label = level.label if level else ""
        log.info("settings v%d saved (%s): %s", saved.version, label, ", ".join(paths))
        self._deps.events.publish(settings_changed(saved.version, paths, label))
        return SettingsUpdate(saved, changes)
