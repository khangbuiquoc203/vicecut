"""SQLite repository of TikTok accounts (credentials live elsewhere: profile dir / token file)."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import datetime

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.application.ports import Clock
from vicecut.domain.accounts import Account, AccountMethod, AccountStatus
from vicecut.domain.errors import NotFoundError

_COLUMNS = "id, name, method, status, created_at, updated_at"


class SqliteAccountRepository:
    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def list(self) -> Sequence[Account]:
        with self._db.read() as conn:
            rows = conn.execute(f"SELECT {_COLUMNS} FROM accounts ORDER BY created_at, name")
            return [_account(r) for r in rows.fetchall()]

    def get(self, account_id: str) -> Account:
        with self._db.read() as conn:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM accounts WHERE id=?", (account_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"no account {account_id}")
        return _account(row)

    def has_name(self, name: str) -> bool:
        with self._db.read() as conn:
            return (
                conn.execute("SELECT 1 FROM accounts WHERE name=?", (name,)).fetchone() is not None
            )

    def save(self, account: Account) -> None:
        row = (
            account.id,
            account.name,
            account.method.value,
            account.status.value,
            account.created_at.isoformat(),
            self._clock.now().isoformat(),
        )
        with self._db.transaction() as conn:
            conn.execute(f"INSERT OR REPLACE INTO accounts ({_COLUMNS}) VALUES (?,?,?,?,?,?)", row)

    def delete(self, account_id: str) -> None:
        with self._db.transaction() as conn:
            deleted = conn.execute("DELETE FROM accounts WHERE id=?", (account_id,)).rowcount
        if not deleted:
            raise NotFoundError(f"no account {account_id}")

    def names(self) -> tuple[str, ...]:
        with self._db.read() as conn:
            rows = conn.execute("SELECT name FROM accounts ORDER BY created_at, name").fetchall()
        return tuple(r[0] for r in rows)


def _account(row: sqlite3.Row) -> Account:
    return Account(
        id=row["id"],
        name=row["name"],
        method=AccountMethod(row["method"]),
        status=AccountStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )
