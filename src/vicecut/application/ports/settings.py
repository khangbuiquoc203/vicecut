"""Ports for user settings (stored in the DB) and secrets (vault + environment)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from vicecut.domain.app_settings import AppSettings


class SettingsProvider(Protocol):
    """An immutable snapshot of the current settings; safe to call from any thread, often."""

    def current(self) -> AppSettings: ...


@dataclass(frozen=True, slots=True)
class SettingsHistoryEntry:
    """The settings as saved at ``version`` (restoring it creates a new version)."""

    id: int
    version: int
    changed_paths: tuple[str, ...]
    created_at: datetime
    settings: AppSettings


class SettingsRepository(Protocol):
    def exists(self) -> bool: ...

    def load(self) -> AppSettings:
        """Raises ``NotFoundError`` before the first import."""
        ...

    def create(self, settings: AppSettings, created_at: datetime) -> None:
        """First import only; raises ``VersionConflictError`` when settings already exist."""
        ...

    def save(self, settings: AppSettings, expected_version: int, changed: Sequence[str]) -> None:
        """Compare-and-swap on ``expected_version``; raises ``StaleSettingsError`` on a clash.
        Also records a history entry (the newest 50 are kept)."""
        ...

    def history(self, limit: int) -> Sequence[SettingsHistoryEntry]: ...

    def history_entry(self, entry_id: int) -> SettingsHistoryEntry:
        """Raises ``NotFoundError``."""
        ...


class SecretVault(Protocol):
    """Encrypted at rest. Values never leave the process except to the service that needs them."""

    def names(self) -> frozenset[str]: ...

    def read(self, name: str) -> str:
        """Raises ``NotFoundError``."""
        ...

    def updated_at(self, name: str) -> datetime:
        """Raises ``NotFoundError``."""
        ...

    def write(self, name: str, value: str) -> None: ...

    def delete(self, name: str) -> None:
        """Raises ``NotFoundError``."""
        ...


class Environment(Protocol):
    def get(self, name: str) -> str:
        """Empty string when the variable is not set."""
        ...


@dataclass(frozen=True, slots=True)
class LlmProbeResult:
    latency_ms: int
    reply: str
    installed_models: tuple[str, ...]  # from Ollama's /api/tags; empty for other servers


class LlmProbe(Protocol):
    def probe(self, base_url: str, model: str, api_key: str, timeout_s: float) -> LlmProbeResult:
        """One tiny chat request. Raises ``ExternalServiceError`` (with a readable reason)."""
        ...


class TestMessenger(Protocol):
    def send(self, bot_token: str, chat_id: str, text: str) -> None:
        """Raises ``ExternalServiceError``; the token never appears in the error."""
        ...


class FramePreviewer(Protocol):
    def preview(self, settings: AppSettings, source: Path | None) -> bytes:
        """A PNG frame styled like a rendered clip (hook + one subtitle line). ``source``: a
        video to take the background from (None = plain background)."""
        ...
