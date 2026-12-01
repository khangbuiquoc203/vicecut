"""Settings while the engine runs: snapshot holders and components rebuilt when settings change.

``Rebuilt`` is the hot-apply mechanism (ADR 0004): a component is built from the current settings
and rebuilt only when the part of the settings it depends on (its ``key``) changed. Callers ask
for the component at the moment they use it (per clip, per tick, per post), so a saved change
takes effect on the next use without restarting the engine.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Hashable
from dataclasses import dataclass

from vicecut.application.ports import SettingsProvider
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import ConfigError


@dataclass(frozen=True, slots=True)
class StaticSettings:
    """Fixed settings (the CLI reads them from config.toml once)."""

    settings: AppSettings

    def current(self) -> AppSettings:
        return self.settings


class SettingsHolder:
    """The live snapshot Studio's engine reads; replaced atomically by ``SettingsService``."""

    def __init__(self) -> None:
        self._settings: AppSettings | None = None

    def current(self) -> AppSettings:
        settings = self._settings
        if settings is None:
            raise ConfigError("settings are not loaded yet")
        return settings

    def replace(self, settings: AppSettings) -> None:
        self._settings = settings  # a single reference assignment: readers never see half a value


class Rebuilt[T]:
    def __init__(
        self,
        provider: SettingsProvider,
        key: Callable[[AppSettings], Hashable],
        build: Callable[[AppSettings], T],
    ) -> None:
        self._provider = provider
        self._key = key
        self._build = build
        self._lock = threading.Lock()
        self._built: tuple[Hashable, T] | None = None

    def get(self) -> T:
        settings = self._provider.current()
        key = self._key(settings)
        with self._lock:  # one rebuild at a time (e.g. loading a new Whisper model)
            if self._built is None or self._built[0] != key:
                self._built = (key, self._build(settings))
            return self._built[1]
