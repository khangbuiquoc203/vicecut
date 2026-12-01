"""SecretVault on disk: values encrypted with Fernet (AES-128-CBC + HMAC-SHA256).

The key lives in ``data/secret.key`` and the encrypted values in ``data/secrets.json``. Both
files are restricted to the current user: ``chmod 600`` on POSIX; on Windows inheritance is
removed and only the current user is granted access (``icacls``). Anyone who can read the key
file can decrypt the values; that is the limit of a self-hosted vault without an OS keyring.
"""

from __future__ import annotations

import getpass
import json
import logging
import os
import subprocess
import threading
from datetime import datetime
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from vicecut.application.ports import Clock
from vicecut.domain.errors import ExternalServiceError, NotFoundError

log = logging.getLogger(__name__)
KEY_FILE = "secret.key"
STORE_FILE = "secrets.json"
_ICACLS_TIMEOUT_S = 10


class SecretVaultError(ExternalServiceError):
    """The vault could not be read (wrong key, damaged file)."""


class FernetSecretVault:
    def __init__(self, directory: Path, clock: Clock) -> None:
        self._dir = directory
        self._clock = clock
        self._lock = threading.Lock()

    def names(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._load())

    def read(self, name: str) -> str:
        with self._lock:
            entry = self._entry(name)
            try:
                return self._fernet().decrypt(entry["token"].encode()).decode()
            except InvalidToken as exc:
                raise SecretVaultError(f"cannot decrypt {name}: was {KEY_FILE} replaced?") from exc

    def updated_at(self, name: str) -> datetime:
        with self._lock:
            return datetime.fromisoformat(self._entry(name)["updated_at"])

    def write(self, name: str, value: str) -> None:
        with self._lock:
            store = self._load()
            token = self._fernet().encrypt(value.encode()).decode()
            store[name] = {"token": token, "updated_at": self._clock.now().isoformat()}
            self._save(store)

    def delete(self, name: str) -> None:
        with self._lock:
            store = self._load()
            if name not in store:
                raise NotFoundError(f"secret {name} is not set")
            del store[name]
            self._save(store)

    def _entry(self, name: str) -> dict[str, str]:
        store = self._load()
        if name not in store:
            raise NotFoundError(f"secret {name} is not set")
        return store[name]

    def _fernet(self) -> Fernet:
        path = self._dir / KEY_FILE
        if not path.exists():
            self._dir.mkdir(parents=True, exist_ok=True)
            path.write_bytes(Fernet.generate_key())
            restrict_to_owner(path)
        return Fernet(path.read_bytes())

    def _load(self) -> dict[str, dict[str, str]]:
        path = self._dir / STORE_FILE
        if not path.exists():
            return {}
        try:
            data: dict[str, dict[str, str]] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SecretVaultError(f"cannot read {path.name}: {exc}") from exc
        return data

    def _save(self, store: dict[str, dict[str, str]]) -> None:
        path = self._dir / STORE_FILE
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(store, indent=1), encoding="utf-8")
        restrict_to_owner(tmp)
        tmp.replace(path)


def restrict_to_owner(path: Path) -> None:
    """Best effort: a failure is logged (with the path only), never raised."""
    if os.name != "nt":
        path.chmod(0o600)
        return
    command = ["icacls", str(path), "/inheritance:r", "/grant:r", f"{getpass.getuser()}:F"]
    try:
        subprocess.run(
            command, capture_output=True, timeout=_ICACLS_TIMEOUT_S, check=True
        )  # fixed argument list, no shell
    except (OSError, subprocess.SubprocessError):
        log.warning("could not restrict access to %s to the current user", path)


class OsEnvironment:
    def get(self, name: str) -> str:
        return os.environ.get(name, "")
