"""Password protection: hashes, sessions, CSRF, the sign-in rate limit, credential stores, API."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FakeClock
from vicecut.adapters.auth.credentials import (
    PASSWORD_ENV,
    EnvironmentCredentialStore,
    FileCredentialStore,
    MemoryCredentialStore,
    OsRandom,
)
from vicecut.application.use_cases.auth import (
    LOGIN_WINDOW,
    MAX_FAILED_LOGINS,
    SESSION_IDLE,
    AuthDeps,
    AuthService,
)
from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import Studio, build_studio, check_bind
from vicecut.domain.errors import (
    AuthenticationError,
    ConfigError,
    CsrfError,
    DomainError,
    ExternalServiceError,
    RateLimitedError,
)
from vicecut.domain.passwords import (
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    SALT_BYTES,
    PasswordHash,
    validate_new_password,
)

PASSWORD = "correct horse battery"  # noqa: S105 - test value
SALT = bytes(range(SALT_BYTES))


class TestPasswordHash:
    def test_matches_only_the_original_password(self) -> None:
        hashed = PasswordHash.create(PASSWORD, SALT)
        assert hashed.matches(PASSWORD) and not hashed.matches(PASSWORD + "x")
        assert PASSWORD.encode() not in hashed.digest

    def test_a_different_salt_gives_a_different_digest(self) -> None:
        other = PasswordHash.create(PASSWORD, bytes(reversed(SALT)))
        assert other.digest != PasswordHash.create(PASSWORD, SALT).digest

    def test_rejects_malformed_hashes(self) -> None:
        with pytest.raises(DomainError, match="malformed"):
            PasswordHash(b"short", b"x" * 32)
        with pytest.raises(DomainError, match="malformed"):
            PasswordHash(SALT, b"short")

    @pytest.mark.parametrize("password", ["", "x" * (MIN_PASSWORD_LENGTH - 1), "x" * 201])
    def test_policy_rejects_bad_lengths(self, password: str) -> None:
        with pytest.raises(DomainError, match="characters long"):
            validate_new_password(password)

    def test_policy_accepts_the_limits(self) -> None:
        for length in (MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH):
            assert len(validate_new_password("x" * length)) == length


class Counter(OsRandom):
    """Predictable tokens: s1/c1 for the first session, s2/c2 for the next..."""

    def __init__(self) -> None:
        self.n = 0

    def token(self) -> str:
        self.n += 1
        return f"tok{self.n}"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def auth(clock: FakeClock) -> AuthService:
    service = AuthService(AuthDeps(MemoryCredentialStore(), Counter(), clock))
    service.set_password("", PASSWORD)
    return service


class TestService:
    def test_without_a_password_everything_is_open(self, clock: FakeClock) -> None:
        service = AuthService(AuthDeps(MemoryCredentialStore(), Counter(), clock))
        assert not service.enabled
        assert service.state(None).authenticated
        service.authorize(None, None, mutating=True)
        with pytest.raises(AuthenticationError, match="no password"):
            service.login("1.2.3.4", "anything")

    def test_login_opens_a_session_and_logout_closes_it(self, auth: AuthService) -> None:
        assert not auth.state(None).authenticated
        ticket = auth.login("c", PASSWORD)
        assert auth.state(ticket.token).authenticated
        auth.logout(ticket.token)
        assert not auth.state(ticket.token).authenticated
        with pytest.raises(AuthenticationError, match="sign in"):
            auth.authorize(ticket.token, ticket.csrf, mutating=False)

    def test_wrong_password_is_refused_without_saying_why(self, auth: AuthService) -> None:
        with pytest.raises(AuthenticationError, match="wrong password"):
            auth.login("c", "nope")

    def test_changes_need_the_sessions_csrf_token(self, auth: AuthService) -> None:
        ticket = auth.login("c", PASSWORD)
        auth.authorize(ticket.token, None, mutating=False)  # reading needs no token
        auth.authorize(ticket.token, ticket.csrf, mutating=True)
        for bad in (None, "", "other"):
            with pytest.raises(CsrfError):
                auth.authorize(ticket.token, bad, mutating=True)

    def test_a_token_from_another_session_is_not_accepted(self, auth: AuthService) -> None:
        first, second = auth.login("c", PASSWORD), auth.login("c", PASSWORD)
        with pytest.raises(CsrfError):
            auth.authorize(first.token, second.csrf, mutating=True)

    def test_idle_sessions_expire_and_activity_keeps_them(
        self, auth: AuthService, clock: FakeClock
    ) -> None:
        ticket = auth.login("c", PASSWORD)
        clock.current += SESSION_IDLE - timedelta(minutes=1)
        assert auth.state(ticket.token).authenticated  # touched: the clock restarts
        clock.current += SESSION_IDLE - timedelta(minutes=1)
        assert auth.state(ticket.token).authenticated
        clock.current += SESSION_IDLE + timedelta(minutes=1)
        assert not auth.state(ticket.token).authenticated

    def test_changing_the_password_needs_the_current_one_and_ends_all_sessions(
        self, auth: AuthService
    ) -> None:
        ticket = auth.login("c", PASSWORD)
        with pytest.raises(AuthenticationError, match="current password"):
            auth.set_password("wrong", "a brand new password")
        auth.set_password(PASSWORD, "a brand new password")
        assert not auth.state(ticket.token).authenticated
        assert auth.login("c", "a brand new password").token
        with pytest.raises(DomainError, match="characters long"):
            auth.set_password("a brand new password", "short")


class TestLoginLimit:
    def test_five_failures_lock_the_client_out_for_a_minute(
        self, auth: AuthService, clock: FakeClock
    ) -> None:
        for _ in range(MAX_FAILED_LOGINS):
            with pytest.raises(AuthenticationError):
                auth.login("bad", "nope")
        with pytest.raises(RateLimitedError) as locked:
            auth.login("bad", PASSWORD)  # even the right password waits
        assert 1 <= locked.value.retry_after_s <= int(LOGIN_WINDOW.total_seconds()) + 1
        assert auth.login("good", PASSWORD).token  # other clients are unaffected
        clock.current += LOGIN_WINDOW + timedelta(seconds=1)
        assert auth.login("bad", PASSWORD).token

    def test_a_success_clears_earlier_failures(self, auth: AuthService) -> None:
        for _ in range(MAX_FAILED_LOGINS - 1):
            with pytest.raises(AuthenticationError):
                auth.login("c", "nope")
        auth.login("c", PASSWORD)
        for _ in range(MAX_FAILED_LOGINS - 1):
            with pytest.raises(AuthenticationError):
                auth.login("c", "nope")


class TestCredentialStores:
    def test_file_store_round_trip(self, tmp_path: Path) -> None:
        store = FileCredentialStore(tmp_path / "data")
        assert store.load() is None
        hashed = PasswordHash.create(PASSWORD, SALT)
        store.save(hashed)
        assert store.load() == hashed
        assert PASSWORD not in (tmp_path / "data" / "auth.json").read_text(encoding="utf-8")

    def test_file_store_reports_a_damaged_file(self, tmp_path: Path) -> None:
        (tmp_path / "auth.json").write_text("{not json", encoding="utf-8")
        with pytest.raises(ExternalServiceError, match=r"auth.json"):
            FileCredentialStore(tmp_path).load()

    def test_the_environment_wins_and_cannot_be_changed_from_the_app(self, tmp_path: Path) -> None:
        file_store = FileCredentialStore(tmp_path)
        file_store.save(PasswordHash.create("from the file", SALT))
        store = EnvironmentCredentialStore(file_store, PASSWORD)
        loaded = store.load()
        assert loaded is not None and loaded.matches(PASSWORD)
        with pytest.raises(DomainError, match=PASSWORD_ENV):
            store.save(PasswordHash.create("x" * 12, SALT))

    def test_without_the_environment_the_file_is_used(self, tmp_path: Path) -> None:
        store = EnvironmentCredentialStore(FileCredentialStore(tmp_path), "")
        assert store.load() is None
        store.save(PasswordHash.create(PASSWORD, SALT))
        loaded = store.load()
        assert loaded is not None and loaded.matches(PASSWORD)

    def test_random_values_are_unique_and_long_enough(self) -> None:
        random = OsRandom()
        assert len({random.token() for _ in range(50)}) == 50
        assert len(random.token()) >= 40 and len(random.salt()) == SALT_BYTES


def test_binding_beyond_localhost_needs_a_password() -> None:
    check_bind("0.0.0.0", password_protected=True)  # noqa: S104 - the point of the test
    with pytest.raises(ConfigError, match="set-password"):
        check_bind("0.0.0.0", password_protected=False)  # noqa: S104


@pytest.fixture
def studio(tmp_path: Path) -> Iterator[Studio]:
    built = build_studio(DemoStudioAdapters(tmp_path, step_s=0.0), demo=True, spa_dir=tmp_path)
    yield built
    built.shutdown()


@pytest.fixture
def api(studio: Studio) -> TestClient:
    return TestClient(studio.app)


def protect(api: TestClient) -> None:
    assert api.put("/api/v1/auth/password", json={"new_password": PASSWORD}).status_code == 204


def sign_in(api: TestClient) -> str:
    assert api.post("/api/v1/auth/login", json={"password": PASSWORD}).status_code == 204
    return api.cookies["vc_csrf"]


class TestApi:
    def test_the_demo_starts_open(self, api: TestClient) -> None:
        assert api.get("/api/v1/auth/session").json() == {"enabled": False, "authenticated": True}
        assert api.get("/api/v1/engine").status_code == 200

    def test_once_protected_the_api_needs_a_session(self, api: TestClient) -> None:
        protect(api)
        assert api.get("/api/v1/auth/session").json() == {"enabled": True, "authenticated": False}
        for path in ("/api/v1/engine", "/api/v1/clips", "/api/v1/settings", "/api/v1/events"):
            denied = api.get(path)
            assert denied.status_code == 401, path
            assert denied.json()["code"] == "unauthenticated"
            assert denied.headers["content-type"].startswith("application/problem+json")
        assert api.get("/api/v1/healthz").status_code == 200  # liveness stays public

    def test_sign_in_sets_a_locked_down_session_cookie(self, api: TestClient) -> None:
        protect(api)
        response = api.post("/api/v1/auth/login", json={"password": PASSWORD})
        cookies = {c.split("=")[0]: c for c in response.headers.get_list("set-cookie")}
        session, csrf = cookies["vc_session"].lower(), cookies["vc_csrf"].lower()
        assert "httponly" in session and "samesite=strict" in session
        assert "httponly" not in csrf and "samesite=strict" in csrf  # the SPA reads this one
        assert api.get("/api/v1/engine").status_code == 200

    def test_changes_need_the_csrf_header(self, api: TestClient) -> None:
        protect(api)
        csrf = sign_in(api)
        blocked = api.post("/api/v1/engine:start")
        assert blocked.status_code == 403 and blocked.json()["code"] == "csrf"
        assert (
            api.post("/api/v1/engine:start", headers={"X-CSRF-Token": "forged"}).status_code == 403
        )
        assert api.post("/api/v1/engine:start", headers={"X-CSRF-Token": csrf}).status_code == 200
        assert api.get("/api/v1/engine").status_code == 200  # reads never need it

    def test_wrong_password_then_rate_limit(self, api: TestClient) -> None:
        protect(api)
        for _ in range(MAX_FAILED_LOGINS):
            wrong = api.post("/api/v1/auth/login", json={"password": "nope"})
            assert wrong.status_code == 401
        limited = api.post("/api/v1/auth/login", json={"password": PASSWORD})
        assert limited.status_code == 429 and int(limited.headers["retry-after"]) >= 1

    def test_logout_ends_the_session(self, api: TestClient) -> None:
        protect(api)
        csrf = sign_in(api)
        assert api.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
        assert api.get("/api/v1/engine").status_code == 401

    def test_changing_the_password_through_the_api(self, api: TestClient) -> None:
        protect(api)
        csrf = sign_in(api)
        headers = {"X-CSRF-Token": csrf}
        bad = api.put("/api/v1/auth/password", headers=headers, json={"new_password": "x" * 12})
        assert bad.status_code == 401  # the current password is required
        ok = api.put(
            "/api/v1/auth/password",
            headers=headers,
            json={"current_password": PASSWORD, "new_password": "another long password"},
        )
        assert ok.status_code == 204
        assert api.get("/api/v1/engine").status_code == 401  # signed out everywhere

    def test_a_too_short_new_password_is_a_validation_error(self, api: TestClient) -> None:
        short = api.put("/api/v1/auth/password", json={"new_password": "short"})
        assert short.status_code == 422 and "characters long" in short.json()["detail"]
