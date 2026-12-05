"""The Studio password: scrypt hashes (``hashlib``, pure computation) and the password policy.

The salt is passed in, never generated here: the domain draws no randomness.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

from vicecut.domain.errors import DomainError

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 200
SALT_BYTES = 16
_N, _R, _P, _DKLEN = 2**14, 8, 1, 32  # ~16 MiB of memory, ~50 ms: fine for a login form


@dataclass(frozen=True, slots=True)
class PasswordHash:
    salt: bytes
    digest: bytes

    def __post_init__(self) -> None:
        if len(self.salt) < SALT_BYTES or len(self.digest) != _DKLEN:
            raise DomainError("malformed password hash")

    @classmethod
    def create(cls, password: str, salt: bytes) -> PasswordHash:
        return cls(salt, _derive(password, salt))

    def matches(self, password: str) -> bool:
        return hmac.compare_digest(self.digest, _derive(password, self.salt))


def validate_new_password(password: str) -> str:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise DomainError(
            f"password must be {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters long"
        )
    return password


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=_DKLEN)
