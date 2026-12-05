"""SettingsService on the real SQLite repository: import, versions, events, history, secrets."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.adapters.storage.sqlite import Database
from vicecut.adapters.storage.sqlite.settings_store import HISTORY_KEPT, SqliteSettingsRepository
from vicecut.application.settings_runtime import Rebuilt, SettingsHolder, StaticSettings
from vicecut.application.use_cases.secrets import SecretService, SecretSource
from vicecut.application.use_cases.settings import SettingsService, SettingsServiceDeps
from vicecut.domain.app_settings import AppSettings, SensitivityPreset, StaleSettingsError
from vicecut.domain.errors import ConfigError, DomainError, NotFoundError, VersionConflictError
from vicecut.domain.settings_changes import SecretName
from vicecut.domain.settings_schema import ApplyLevel
from vicecut.domain.settings_validation import InvalidSettingsError


@dataclass
class MemoryVault:
    values: dict[str, str] = field(default_factory=dict)

    def names(self) -> frozenset[str]:
        return frozenset(self.values)

    def read(self, name: str) -> str:
        if name not in self.values:
            raise NotFoundError(name)
        return self.values[name]

    def updated_at(self, name: str) -> datetime:
        return datetime(2026, 11, 22, tzinfo=UTC)

    def write(self, name: str, value: str) -> None:
        self.values[name] = value

    def delete(self, name: str) -> None:
        self.read(name)
        del self.values[name]


@dataclass
class FakeEnv:
    values: dict[str, str] = field(default_factory=dict)

    def get(self, name: str) -> str:
        return self.values.get(name, "")


ENV_VARS = {
    SecretName.TELEGRAM_BOT_TOKEN: "TELEGRAM_BOT_TOKEN",
    SecretName.TIKTOK_CLIENT_KEY: "TIKTOK_CLIENT_KEY",
    SecretName.TIKTOK_CLIENT_SECRET: "TIKTOK_CLIENT_SECRET",
}


@dataclass
class World:
    service: SettingsService
    repo: SqliteSettingsRepository
    holder: SettingsHolder
    bus: InMemoryEventBus
    secrets: SecretService
    env: FakeEnv


@pytest.fixture
def world(tmp_path: Path) -> World:
    db = Database(tmp_path / "db.sqlite", FakeClock())
    db.migrate()
    repo, holder, bus, env = (
        SqliteSettingsRepository(db, FakeClock()),
        SettingsHolder(),
        InMemoryEventBus(),
        FakeEnv(),
    )
    secrets = SecretService(MemoryVault(), env, ENV_VARS)
    service = SettingsService(SettingsServiceDeps(repo, holder, secrets, bus, FakeClock()))
    return World(service, repo, holder, bus, secrets, env)


def from_config(score: int = 7) -> AppSettings:
    return replace(AppSettings(), ai=replace(AppSettings().ai, min_viral_score=score))


def test_first_run_imports_config_and_later_runs_keep_the_db(world: World) -> None:
    assert world.service.ignored_config_paths == ()
    with pytest.raises(ConfigError):
        world.holder.current()
    startup = world.service.initialize(from_config(7))
    assert startup.imported and startup.ignored_config_paths == ()
    assert world.service.get().ai.min_viral_score == 7 and world.service.get().version == 1
    again = world.service.initialize(from_config(7))
    assert not again.imported and world.repo.load() == world.service.get()
    world.service.update({"ai": {"min_viral_score": 8}}, 1)
    drift = world.service.initialize(from_config(7))
    assert drift.ignored_config_paths == ("ai.min_viral_score",)
    assert world.service.ignored_config_paths == ("ai.min_viral_score",)
    world.service.update({"ai": {"min_viral_score": 7}}, 2)  # back to the file's value
    assert world.service.ignored_config_paths == ()
    with pytest.raises(VersionConflictError):
        world.repo.create(AppSettings(), datetime(2026, 11, 22, tzinfo=UTC))


def test_update_bumps_version_announces_and_rejects_stale_versions(world: World) -> None:
    world.service.initialize(from_config())
    update = world.service.update({"ai": {"min_viral_score": 9}, "live": {"segment_s": 6}}, 1)
    assert update.settings.version == 2 and world.holder.current() == update.settings
    assert [c.path for c in update.changes] == ["ai.min_viral_score", "live.segment_s"]
    events = [e.event for e in world.bus.since(0)]
    assert [(e.name, dict(e.payload)) for e in events] == [
        (
            "settings.changed",
            {
                "version": 2,
                "paths": "ai.min_viral_score,live.segment_s",
                "apply_level": "engine_restart",
            },
        )
    ]
    with pytest.raises(StaleSettingsError):
        world.service.update({"ai": {"min_viral_score": 5}}, 1)
    with pytest.raises(StaleSettingsError):  # someone else saved behind the holder's back
        world.repo.save(update.settings.with_version(3), 1, ())
    assert world.service.update({"ai": {"min_viral_score": 9}}, 2).changes == ()


def test_invalid_patch_reports_paths_and_saves_nothing(world: World) -> None:
    world.service.initialize(from_config())
    with pytest.raises(InvalidSettingsError) as caught:
        world.service.update({"ai": {"min_viral_score": 11}, "render": {"crf": "x"}}, 1)
    assert {e.path for e in caught.value.errors} == {"render.crf"}  # type errors come first
    with pytest.raises(InvalidSettingsError) as caught:
        world.service.update({"ai": {"min_viral_score": 11}}, 1)
    assert [e.path for e in caught.value.errors] == ["ai.min_viral_score"]
    assert world.repo.load().version == 1


def test_preset_reset_history_and_revert(world: World) -> None:
    world.service.initialize(from_config())
    aggressive = world.service.apply_preset(SensitivityPreset.AGGRESSIVE, 1).settings
    assert aggressive.preset is SensitivityPreset.AGGRESSIVE
    custom = world.service.update({"detection": {"debounce_s": 50}}, 2).settings
    assert custom.preset is SensitivityPreset.CUSTOM
    reset = world.service.reset_section("detection", 3).settings
    assert reset.detection == AppSettings().detection and reset.ai.min_viral_score == 7
    with pytest.raises(DomainError):
        world.service.reset_section("nope", 4)
    history = world.service.history(10)
    assert [h.version for h in history] == [4, 3, 2, 1]
    assert history[-1].changed_paths == ("(imported from config.toml)",)
    reverted = world.service.revert(history[1].id, 4)  # back to the custom detection
    assert reverted.settings.version == 5 and reverted.settings.detection == custom.detection
    with pytest.raises(NotFoundError):
        world.service.revert(999, 5)


def test_history_keeps_the_newest_entries(world: World) -> None:
    world.service.initialize(from_config())
    for version in range(1, HISTORY_KEPT + 5):
        world.service.update({"ai": {"min_viral_score": (version + 1) % 2 * 3 + 4}}, version)
    assert len(world.service.history(100)) == HISTORY_KEPT


def test_official_mode_and_telegram_need_their_secrets(world: World) -> None:
    world.service.initialize(from_config())
    with pytest.raises(InvalidSettingsError) as caught:
        world.service.update({"publishing": {"mode": "official"}}, 1)
    assert {e.code for e in caught.value.errors} == {"missing_secret"}
    world.secrets.put(SecretName.TIKTOK_CLIENT_KEY, " key ")
    world.env.values["TIKTOK_CLIENT_SECRET"] = "from-env"  # noqa: S105 - fake env value
    assert world.service.update({"publishing": {"mode": "official"}}, 1).settings.version == 2


def test_secrets_env_wins_and_values_are_write_only(world: World) -> None:
    secrets = world.secrets
    assert secrets.status(SecretName.TELEGRAM_BOT_TOKEN).source is SecretSource.NONE
    assert secrets.value(SecretName.TELEGRAM_BOT_TOKEN) == ""
    secrets.put(SecretName.TELEGRAM_BOT_TOKEN, "vault-token")
    status = secrets.status(SecretName.TELEGRAM_BOT_TOKEN)
    assert status.source is SecretSource.VAULT and status.is_set and status.updated_at is not None
    assert secrets.value(SecretName.TELEGRAM_BOT_TOKEN) == "vault-token"
    world.env.values["TELEGRAM_BOT_TOKEN"] = "env-token"  # noqa: S105 - fake env value
    assert secrets.value(SecretName.TELEGRAM_BOT_TOKEN) == "env-token"
    assert secrets.status(SecretName.TELEGRAM_BOT_TOKEN).source is SecretSource.ENVIRONMENT
    with pytest.raises(DomainError):
        secrets.put(SecretName.TELEGRAM_BOT_TOKEN, "x")
    with pytest.raises(DomainError):
        secrets.delete(SecretName.TELEGRAM_BOT_TOKEN)
    del world.env.values["TELEGRAM_BOT_TOKEN"]
    secrets.delete(SecretName.TELEGRAM_BOT_TOKEN)
    assert SecretName.TELEGRAM_BOT_TOKEN not in secrets.available()
    with pytest.raises(DomainError):
        secrets.put(SecretName.LLM_API_KEY, "   ")
    assert "vault-token" not in repr(secrets.statuses())


def test_rebuilt_components_follow_their_part_of_the_settings() -> None:
    holder = SettingsHolder()
    holder.replace(AppSettings())
    builds: list[int] = []

    def build(s: AppSettings) -> int:
        builds.append(s.ai.min_viral_score)
        return s.ai.min_viral_score

    bound = Rebuilt(holder, lambda s: s.ai, build)
    assert bound.get() == 6 and bound.get() == 6 and builds == [6]
    holder.replace(
        replace(AppSettings(), version=2, live=replace(AppSettings().live, max_sessions=2))
    )
    assert bound.get() == 6 and builds == [6]  # unrelated section: no rebuild
    holder.replace(replace(AppSettings(), ai=replace(AppSettings().ai, min_viral_score=8)))
    assert bound.get() == 8 and builds == [6, 8]
    assert StaticSettings(AppSettings()).current() == AppSettings()
    assert ApplyLevel.IMMEDIATE < ApplyLevel.ENGINE_RESTART
