"""Use cases: password protection: sign in/out, session and CSRF checks, set the password.

Sessions live in memory (a restart signs everyone out) and the CSRF token is bound to the session
(synchroniser token): a state-changing request must echo it in ``X-CSRF-Token``.
"""

from __future__ import annotations

import hmac
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta

from vicecut.application.ports import Clock
from vicecut.application.ports.auth import CredentialStore, SecureRandom
from vicecut.domain.errors import AuthenticationError, CsrfError, RateLimitedError
from vicecut.domain.passwords import PasswordHash, validate_new_password

SESSION_IDLE = timedelta(hours=12)
LOGIN_WINDOW = timedelta(minutes=1)
MAX_FAILED_LOGINS = 5


@dataclass(frozen=True, slots=True)
class SessionTicket:
    token: str
    csrf: str


@dataclass(frozen=True, slots=True)
class AuthState:
    enabled: bool
    authenticated: bool


@dataclass(slots=True)
class _Session:
    csrf: str
    last_seen: datetime


class LoginLimiter:
    """At most ``MAX_FAILED_LOGINS`` failures per client per window; a success clears them."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._failures: dict[str, deque[datetime]] = {}

    def check(self, client: str) -> None:
        recent = self._recent(client)
        if len(recent) >= MAX_FAILED_LOGINS:
            wait = recent[0] + LOGIN_WINDOW - self._clock.now()
            raise RateLimitedError(max(1, int(wait.total_seconds()) + 1))

    def failed(self, client: str) -> None:
        self._failures.setdefault(client, deque()).append(self._clock.now())

    def succeeded(self, client: str) -> None:
        self._failures.pop(client, None)

    def _recent(self, client: str) -> deque[datetime]:
        failures = self._failures.get(client)
        if failures is None:
            return deque()
        cutoff = self._clock.now() - LOGIN_WINDOW
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            del self._failures[client]
        return failures


@dataclass(frozen=True, slots=True)
class AuthDeps:
    store: CredentialStore
    random: SecureRandom
    clock: Clock


class AuthService:
    def __init__(self, deps: AuthDeps) -> None:
        self._deps = deps
        self._lock = threading.Lock()
        self._sessions: dict[str, _Session] = {}
        self._limiter = LoginLimiter(deps.clock)

    @property
    def enabled(self) -> bool:
        return self._deps.store.load() is not None

    def login(self, client: str, password: str) -> SessionTicket:
        stored = self._deps.store.load()
        if stored is None:
            raise AuthenticationError("Studio has no password; there is nothing to sign in to")
        self._limiter.check(client)
        if not stored.matches(password):
            self._limiter.failed(client)
            raise AuthenticationError("wrong password")
        self._limiter.succeeded(client)
        ticket = SessionTicket(self._deps.random.token(), self._deps.random.token())
        with self._lock:
            self._sessions[ticket.token] = _Session(ticket.csrf, self._deps.clock.now())
        return ticket

    def logout(self, token: str | None) -> None:
        with self._lock:
            self._sessions.pop(token or "", None)

    def state(self, token: str | None) -> AuthState:
        if not self.enabled:
            return AuthState(enabled=False, authenticated=True)
        return AuthState(enabled=True, authenticated=self._touch(token) is not None)

    def authorize(self, token: str | None, csrf: str | None, mutating: bool) -> None:
        """Raises ``AuthenticationError`` / ``CsrfError``; a no-op while Studio has no password."""
        if not self.enabled:
            return
        session = self._touch(token)
        if session is None:
            raise AuthenticationError("sign in first")
        if mutating and not hmac.compare_digest(session.csrf, csrf or ""):
            raise CsrfError("missing or wrong CSRF token")

    def set_password(self, current: str, new: str) -> None:
        stored = self._deps.store.load()
        if stored is not None and not stored.matches(current):
            raise AuthenticationError("the current password is wrong")
        hashed = PasswordHash.create(validate_new_password(new), self._deps.random.salt())
        self._deps.store.save(hashed)
        with self._lock:
            self._sessions.clear()  # everyone signs in again with the new password

    def _touch(self, token: str | None) -> _Session | None:
        now = self._deps.clock.now()
        with self._lock:
            session = self._sessions.get(token or "")
            if session is None:
                return None
            if now - session.last_seen > SESSION_IDLE:
                del self._sessions[token or ""]
                return None
            session.last_seen = now
            return session
