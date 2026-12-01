"""Where the Studio password lives: ``data/auth.json`` (scrypt hash, owner-only) or, when the
``VICECUT_PASSWORD`` environment variable is set, that variable (headless/Docker setups)."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from vicecut.adapters.secrets.fernet_vault import restrict_to_owner
from vicecut.domain.errors import DomainError, ExternalServiceError
from vicecut.domain.passwords import SALT_BYTES, PasswordHash

AUTH_FILE = "auth.json"
PASSWORD_ENV = "VICECUT_PASSWORD"  # noqa: S105 - the variable's name, not a secret


class OsRandom:
    def token(self) -> str:
        return secrets.token_urlsafe(32)

    def salt(self) -> bytes:
        return os.urandom(SALT_BYTES)


class FileCredentialStore:
    def __init__(self, directory: Path) -> None:
        self._path = directory / AUTH_FILE

    def load(self) -> PasswordHash | None:
        if not self._path.exists():
            return None
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return PasswordHash(bytes.fromhex(data["salt"]), bytes.fromhex(data["digest"]))
        except (OSError, ValueError, KeyError, DomainError) as exc:
            raise ExternalServiceError(f"cannot read {AUTH_FILE}: {exc}") from exc

    def save(self, hashed: PasswordHash) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"salt": hashed.salt.hex(), "digest": hashed.digest.hex()}))
        restrict_to_owner(tmp)
        tmp.replace(self._path)


class EnvironmentCredentialStore:
    """The environment wins over the file; the password then cannot be changed from the UI."""

    def __init__(self, fallback: FileCredentialStore, env_password: str) -> None:
        self._fallback = fallback
        self._env = (
            PasswordHash.create(env_password, os.urandom(SALT_BYTES)) if env_password else None
        )

    def load(self) -> PasswordHash | None:
        return self._env or self._fallback.load()

    def save(self, hashed: PasswordHash) -> None:
        if self._env is not None:
            raise DomainError(
                f"the password is set by {PASSWORD_ENV}; change that variable instead"
            )
        self._fallback.save(hashed)


def credential_store(directory: Path) -> EnvironmentCredentialStore:
    return EnvironmentCredentialStore(
        FileCredentialStore(directory), os.environ.get(PASSWORD_ENV, "")
    )


class MemoryCredentialStore:
    """Demo mode: nothing is written to disk."""

    def __init__(self) -> None:
        self._hash: PasswordHash | None = None

    def load(self) -> PasswordHash | None:
        return self._hash

    def save(self, hashed: PasswordHash) -> None:
        self._hash = hashed
