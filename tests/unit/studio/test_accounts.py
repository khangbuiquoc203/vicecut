"""TikTok accounts: validation, the service, the SQLite store, readiness and the API."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FakeClock, SequentialIds
from vicecut.adapters.storage.sqlite import Database
from vicecut.adapters.storage.sqlite.account_store import SqliteAccountRepository
from vicecut.adapters.tiktok.readiness import FsAccountReadiness
from vicecut.application.use_cases.accounts import AccountService, AccountServiceDeps
from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import Studio, build_studio
from vicecut.domain.accounts import Account, AccountMethod, AccountStatus, validate_account_name
from vicecut.domain.errors import DomainError, NotFoundError

NOW = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)


@dataclass
class InMemoryAccounts:
    rows: dict[str, Account] = field(default_factory=dict)

    def list(self) -> list[Account]:
        return list(self.rows.values())

    def get(self, account_id: str) -> Account:
        if account_id not in self.rows:
            raise NotFoundError(account_id)
        return self.rows[account_id]

    def has_name(self, name: str) -> bool:
        return any(a.name == name for a in self.rows.values())

    def save(self, account: Account) -> None:
        self.rows[account.id] = account

    def delete(self, account_id: str) -> None:
        self.get(account_id)
        del self.rows[account_id]

    def names(self) -> tuple[str, ...]:
        return tuple(a.name for a in self.rows.values())


class Readiness:
    def __init__(self) -> None:
        self.ready: set[str] = set()

    def status(self, name: str, method: AccountMethod) -> AccountStatus:
        return AccountStatus.CONNECTED if name in self.ready else AccountStatus.NEEDS_LOGIN


Parts = tuple[AccountService, InMemoryAccounts, Readiness]


@pytest.fixture
def parts() -> Parts:
    repo, readiness = InMemoryAccounts(), Readiness()
    deps = AccountServiceDeps(repo, readiness, FakeClock(), SequentialIds("acc"))
    return AccountService(deps), repo, readiness


class TestValidation:
    @pytest.mark.parametrize("name", ["main", "Main-1", "a.b_c-d", "x" * 40])
    def test_accepts_safe_names(self, name: str) -> None:
        assert validate_account_name(f"  {name} ") == name

    @pytest.mark.parametrize(
        "name", ["", "  ", "../x", "a/b", "-x", "a b", "x" * 41, "a\\b", "Nhà"]
    )
    def test_rejects_names_that_could_escape_the_data_folder(self, name: str) -> None:
        with pytest.raises(DomainError, match="account name"):
            validate_account_name(name)

    def test_created_at_needs_a_timezone(self) -> None:
        naive = datetime(2026, 1, 1)
        with pytest.raises(DomainError, match="timezone"):
            Account("1", "main", AccountMethod.BROWSER, AccountStatus.CONNECTED, naive)


class TestService:
    def test_add_checks_credentials_and_refuses_duplicates(self, parts: Parts) -> None:
        service, _, readiness = parts
        readiness.ready.add("main")
        assert service.add("main", AccountMethod.BROWSER).status is AccountStatus.CONNECTED
        assert service.add("second", AccountMethod.OFFICIAL).status is AccountStatus.NEEDS_LOGIN
        with pytest.raises(DomainError, match="already exists"):
            service.add(" main ", AccountMethod.OFFICIAL)

    def test_listing_notices_a_login_done_elsewhere(self, parts: Parts) -> None:
        service, repo, readiness = parts
        account = service.add("main", AccountMethod.BROWSER)
        assert [a.status for a in service.list()] == [AccountStatus.NEEDS_LOGIN]
        readiness.ready.add("main")
        assert service.verify(account.id).status is AccountStatus.CONNECTED
        assert repo.get(account.id).status is AccountStatus.CONNECTED  # and it is remembered

    def test_remove_and_unknown_ids(self, parts: Parts) -> None:
        service, repo, _ = parts
        account = service.add("main", AccountMethod.BROWSER)
        service.remove(account.id)
        assert repo.rows == {}
        with pytest.raises(NotFoundError):
            service.remove(account.id)
        with pytest.raises(NotFoundError):
            service.verify("nope")

    def test_import_only_fills_an_empty_list(self, parts: Parts) -> None:
        service, repo, _ = parts
        assert service.import_names(["a", "b"]) == 2
        assert service.import_names(["c"]) == 0
        assert repo.names() == ("a", "b")


class TestStore:
    def test_round_trip_ordering_and_names(self, tmp_path: Path) -> None:
        db = Database(tmp_path / "db.sqlite", FakeClock())
        db.migrate()
        repo = SqliteAccountRepository(db, FakeClock())
        first = Account("1", "main", AccountMethod.BROWSER, AccountStatus.CONNECTED, NOW)
        second = Account("2", "alt", AccountMethod.OFFICIAL, AccountStatus.NEEDS_LOGIN, NOW)
        repo.save(second)
        repo.save(first)
        assert repo.get("1") == first and repo.has_name("alt") and not repo.has_name("zzz")
        assert repo.names() == ("alt", "main")  # same created_at: by name
        repo.save(first.with_status(AccountStatus.NEEDS_LOGIN))
        assert repo.get("1").status is AccountStatus.NEEDS_LOGIN
        repo.delete("1")
        assert [a.id for a in repo.list()] == ["2"]
        with pytest.raises(NotFoundError):
            repo.get("1")
        with pytest.raises(NotFoundError):
            repo.delete("1")


class TestReadiness:
    def test_browser_needs_a_non_empty_profile_folder(self, tmp_path: Path) -> None:
        readiness = FsAccountReadiness(tmp_path, lambda name: False)
        assert readiness.status("main", AccountMethod.BROWSER) is AccountStatus.NEEDS_LOGIN
        (tmp_path / "main").mkdir()
        assert readiness.status("main", AccountMethod.BROWSER) is AccountStatus.NEEDS_LOGIN
        (tmp_path / "main" / "Cookies").write_text("x", encoding="utf-8")
        assert readiness.status("main", AccountMethod.BROWSER) is AccountStatus.CONNECTED

    def test_official_needs_a_saved_token(self, tmp_path: Path) -> None:
        readiness = FsAccountReadiness(tmp_path, lambda name: name == "api")
        assert readiness.status("api", AccountMethod.OFFICIAL) is AccountStatus.CONNECTED
        assert readiness.status("other", AccountMethod.OFFICIAL) is AccountStatus.NEEDS_LOGIN


@pytest.fixture
def studio(tmp_path: Path) -> Iterator[Studio]:
    built = build_studio(DemoStudioAdapters(tmp_path, step_s=0.0), demo=True, spa_dir=tmp_path)
    yield built
    built.shutdown()


@pytest.fixture
def api(studio: Studio) -> TestClient:
    return TestClient(studio.app)


class TestApi:
    def test_demo_starts_with_the_main_account(self, api: TestClient) -> None:
        [main] = api.get("/api/v1/accounts").json()
        assert main["name"] == "main" and main["status"] == "connected"

    def test_add_verify_and_remove(self, api: TestClient) -> None:
        created = api.post("/api/v1/accounts", json={"name": "second", "method": "official"})
        assert created.status_code == 201 and created.json()["status"] == "needs_login"
        account_id = created.json()["id"]
        assert api.post(f"/api/v1/accounts/{account_id}:verify").json()["name"] == "second"
        assert api.delete(f"/api/v1/accounts/{account_id}").status_code == 204
        assert api.post(f"/api/v1/accounts/{account_id}:verify").status_code == 404

    def test_bad_names_and_duplicates_are_rejected(self, api: TestClient) -> None:
        bad = api.post("/api/v1/accounts", json={"name": "../evil", "method": "browser"})
        assert bad.status_code == 422
        dup = api.post("/api/v1/accounts", json={"name": "main", "method": "browser"})
        assert dup.status_code == 422 and "already exists" in dup.json()["detail"]
        wrong = api.post("/api/v1/accounts", json={"name": "ok", "method": "telepathy"})
        assert wrong.status_code == 422
