"""Use cases: the TikTok accounts. Signing in happens outside the web UI (browser window or
OAuth), so Studio only records the account and checks whether its credentials are in place."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.application.ports import AccountReadiness, AccountRepository, Clock, IdFactory
from vicecut.domain.accounts import Account, AccountMethod, validate_account_name
from vicecut.domain.errors import DomainError


@dataclass(frozen=True, slots=True)
class AccountServiceDeps:
    repository: AccountRepository
    readiness: AccountReadiness
    clock: Clock
    ids: IdFactory


class AccountService:
    def __init__(self, deps: AccountServiceDeps) -> None:
        self._deps = deps

    def list(self) -> Sequence[Account]:
        """Statuses are re-checked on every call: a login done in a terminal shows up at once."""
        return [self._refreshed(a) for a in self._deps.repository.list()]

    def add(self, name: str, method: AccountMethod) -> Account:
        cleaned = validate_account_name(name)
        if self._deps.repository.has_name(cleaned):
            raise DomainError(f"account {cleaned!r} already exists")
        account = Account(
            self._deps.ids.new_id(),
            cleaned,
            method,
            self._deps.readiness.status(cleaned, method),
            self._deps.clock.now(),
        )
        self._deps.repository.save(account)
        return account

    def verify(self, account_id: str) -> Account:
        return self._refreshed(self._deps.repository.get(account_id))

    def remove(self, account_id: str) -> None:
        self._deps.repository.delete(account_id)

    def import_names(self, names: Sequence[str]) -> int:
        """First Studio run: the accounts from ``config.toml`` (only into an empty list)."""
        if self._deps.repository.list():
            return 0
        for name in names:
            self.add(name, AccountMethod.BROWSER)
        return len(names)

    def _refreshed(self, account: Account) -> Account:
        status = self._deps.readiness.status(account.name, account.method)
        if status is account.status:
            return account
        changed = account.with_status(status)
        self._deps.repository.save(changed)
        return changed
