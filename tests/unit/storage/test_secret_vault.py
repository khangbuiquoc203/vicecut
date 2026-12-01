"""FernetSecretVault: values are encrypted on disk, survive reopening, and a wrong key fails."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.secrets.fernet_vault import (
    KEY_FILE,
    STORE_FILE,
    FernetSecretVault,
    OsEnvironment,
    SecretVaultError,
)
from vicecut.domain.errors import NotFoundError


def test_round_trip_encrypted_at_rest(tmp_path: Path) -> None:
    vault = FernetSecretVault(tmp_path, FakeClock())
    assert vault.names() == frozenset()
    vault.write("telegram_bot_token", "123:abc-super-secret")
    assert "abc-super-secret" not in (tmp_path / STORE_FILE).read_text(encoding="utf-8")
    reopened = FernetSecretVault(tmp_path, FakeClock())
    assert reopened.read("telegram_bot_token") == "123:abc-super-secret"
    assert reopened.names() == frozenset({"telegram_bot_token"})
    assert reopened.updated_at("telegram_bot_token").tzinfo is not None
    reopened.delete("telegram_bot_token")
    for call in (reopened.read, reopened.updated_at, reopened.delete):
        with pytest.raises(NotFoundError):
            call("telegram_bot_token")


def test_replaced_key_or_damaged_store_is_an_error(tmp_path: Path) -> None:
    vault = FernetSecretVault(tmp_path, FakeClock())
    vault.write("llm_api_key", "sk-1")
    (tmp_path / KEY_FILE).unlink()
    vault.write("other", "x")  # a new key is generated
    with pytest.raises(SecretVaultError):
        vault.read("llm_api_key")
    (tmp_path / STORE_FILE).write_text("{not json", encoding="utf-8")
    with pytest.raises(SecretVaultError):
        vault.names()


def test_environment_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VICECUT_TEST_SECRET", "v")
    monkeypatch.delenv("VICECUT_TEST_MISSING", raising=False)
    env = OsEnvironment()
    assert (env.get("VICECUT_TEST_SECRET"), env.get("VICECUT_TEST_MISSING")) == ("v", "")
    assert json.loads("{}") == {}
