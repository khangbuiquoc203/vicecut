"""Ports for protecting Studio with a password."""

from __future__ import annotations

from typing import Protocol

from vicecut.domain.passwords import PasswordHash


class CredentialStore(Protocol):
    def load(self) -> PasswordHash | None:
        """The password in force, or ``None`` when Studio is not password protected."""
        ...

    def save(self, hashed: PasswordHash) -> None:
        """Raises ``DomainError`` when the password is managed outside Studio (environment)."""
        ...


class SecureRandom(Protocol):
    def token(self) -> str:
        """An unguessable URL-safe string (session ids, CSRF tokens)."""
        ...

    def salt(self) -> bytes: ...
