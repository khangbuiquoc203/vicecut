"""Use case: secrets set from the UI (write-only) with environment variables taking precedence.

Values are only ever returned by ``value()`` to the composition root that builds the adapter
needing them; statuses (``is_set``, ``source``) are what the API exposes. Nothing here logs.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from vicecut.application.ports import Environment, SecretVault
from vicecut.domain.errors import DomainError
from vicecut.domain.settings_changes import SecretName, normalise_secret

MAX_SECRET_LENGTH = 4096


class SecretSource(StrEnum):
    ENVIRONMENT = "environment"
    VAULT = "vault"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class SecretStatus:
    name: SecretName
    source: SecretSource
    env_var: str
    updated_at: datetime | None = None

    @property
    def is_set(self) -> bool:
        return self.source is not SecretSource.NONE


class SecretService:
    def __init__(
        self, vault: SecretVault, environment: Environment, env_vars: Mapping[SecretName, str]
    ) -> None:
        self._vault = vault
        self._environment = environment
        self._env_vars = env_vars

    def statuses(self) -> tuple[SecretStatus, ...]:
        return tuple(self.status(name) for name in SecretName)

    def status(self, name: SecretName) -> SecretStatus:
        env_var = self._env_vars.get(name, "")
        if env_var and self._environment.get(env_var):
            return SecretStatus(name, SecretSource.ENVIRONMENT, env_var)
        if name.value in self._vault.names():
            return SecretStatus(name, SecretSource.VAULT, env_var, self._vault.updated_at(name))
        return SecretStatus(name, SecretSource.NONE, env_var)

    def available(self) -> frozenset[SecretName]:
        return frozenset(s.name for s in self.statuses() if s.is_set)

    def value(self, name: SecretName) -> str:
        """Environment first, then the vault; empty string when not set."""
        status = self.status(name)
        if status.source is SecretSource.ENVIRONMENT:
            return self._environment.get(status.env_var)
        return self._vault.read(name) if status.source is SecretSource.VAULT else ""

    def put(self, name: SecretName, value: str) -> SecretStatus:
        self._refuse_if_from_environment(name)
        cleaned = normalise_secret(name, value)
        if not cleaned or len(cleaned) > MAX_SECRET_LENGTH:
            raise DomainError(f"a secret must be 1–{MAX_SECRET_LENGTH} characters")
        self._vault.write(name, cleaned)
        return self.status(name)

    def delete(self, name: SecretName) -> None:
        self._refuse_if_from_environment(name)
        self._vault.delete(name)

    def _refuse_if_from_environment(self, name: SecretName) -> None:
        status = self.status(name)
        if status.source is SecretSource.ENVIRONMENT:
            raise DomainError(f"{name.value} is set via the environment variable {status.env_var}")
