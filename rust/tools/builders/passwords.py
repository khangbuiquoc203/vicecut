"""Fixtures for `domain/passwords.py`: scrypt digests the Rust port must reproduce byte for byte,
so a password saved by the Python app still signs in, and the length policy in code points."""

from __future__ import annotations

from vicecut.domain.errors import DomainError
from vicecut.domain.passwords import SALT_BYTES, PasswordHash, validate_new_password

SALT = bytes(range(SALT_BYTES))
DIGESTS = [
    ("correct horse battery", SALT),
    ("correct horse battery", bytes(reversed(SALT))),
    ("correct horse batterx", SALT),
    ("mật khẩu của anh em", SALT),
    ("NFC: \u1ec7 / NFD: e\u0323\u0302", SALT),
    ("\U0001f3ae\U0001f525 gta 6", bytes(range(100, 132))),
    ("", SALT),
    ("x" * 200, b"\xff" * 16),
    ("tab\tnew\nline\x00nul", b"\x00" * 24),
]
LENGTHS = [
    "", "x" * 7, "x" * 8, "x" * 200, "x" * 201, "e\u0301" * 4, "\U0001f3ae" * 8, "\U0001f3ae" * 7,
    "\u1ec7" * 200, "\u1ec7" * 201, " " * 8,
]  # fmt: skip


def _validated(password: str) -> dict[str, object]:
    try:
        return {"ok": validate_new_password(password) == password}
    except DomainError as error:
        return {"error": str(error)}


def passwords() -> dict[str, object]:
    return {
        "digests": [
            {"password": p, "salt": s.hex(), "digest": PasswordHash.create(p, s).digest.hex()}
            for p, s in DIGESTS
        ],
        "lengths": [{"password": p, **_validated(p)} for p in LENGTHS],
    }
