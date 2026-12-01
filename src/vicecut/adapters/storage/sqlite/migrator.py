"""Numbered SQL migrations: each applied once, in its own transaction, verified by checksum.

Files live in ``migrations/NNNN_name.sql`` inside this package (shipped in the wheel, read with
``importlib.resources``). Applied migrations are recorded in ``schema_migrations``; a recorded
checksum that no longer matches its file, or a recorded version this code does not know, stops
the start-up with :class:`MigrationError`.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import resources
from importlib.resources.abc import Traversable

from vicecut.application.ports import Clock
from vicecut.domain.errors import ConfigError

_PACKAGE = "vicecut.adapters.storage.sqlite"
_FILE_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")
# Tables every database had before migrations existed: their presence without
# ``schema_migrations`` means "legacy database, 0001 is already applied".
_LEGACY_TABLES = frozenset({"moments", "clips", "publications"})
_BOOKKEEPING = """
CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL,
    applied_at TEXT NOT NULL
)
"""


class MigrationError(ConfigError):
    """The database schema cannot be brought up to date safely."""


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    sql: str

    def __post_init__(self) -> None:
        if self.version < 1:
            raise MigrationError(f"migration version must be >= 1, got {self.version}")

    @property
    def label(self) -> str:
        return f"{self.version:04d}_{self.name}"

    @property
    def checksum(self) -> str:
        """SHA-256 of the SQL with normalised line endings (a git CRLF checkout is no change)."""
        return hashlib.sha256(self.sql.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def packaged_migrations() -> tuple[Migration, ...]:
    """The migrations shipped with this package, ordered and numbered 1..n without gaps."""
    folder = resources.files(_PACKAGE).joinpath("migrations")
    found = sorted(
        (_parse(entry) for entry in folder.iterdir() if entry.name.endswith(".sql")),
        key=lambda m: m.version,
    )
    if [m.version for m in found] != list(range(1, len(found) + 1)):
        raise MigrationError(f"migrations must be numbered 1..n: {[m.label for m in found]}")
    return tuple(found)


def apply_migrations(
    conn: sqlite3.Connection, migrations: Sequence[Migration], clock: Clock
) -> tuple[int, ...]:
    """Bring ``conn`` up to date; returns the versions applied by this call (in order)."""
    with _transaction(conn, "schema_migrations"):
        _bootstrap(conn, migrations, clock)
        _verify(_applied(conn), migrations)
    return tuple(m.version for m in migrations if _apply(conn, m, clock))


def _parse(entry: Traversable) -> Migration:
    match = _FILE_NAME.match(entry.name)
    if match is None:
        raise MigrationError(f"bad migration file name {entry.name!r} (want NNNN_name.sql)")
    return Migration(int(match[1]), match[2], entry.read_text(encoding="utf-8"))


def _bootstrap(conn: sqlite3.Connection, migrations: Sequence[Migration], clock: Clock) -> None:
    existing = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "schema_migrations" in existing:
        return
    conn.execute(_BOOKKEEPING)
    if existing >= _LEGACY_TABLES and migrations and migrations[0].version == 1:
        _record(conn, migrations[0], clock)  # baseline: the tables are there, do not re-run


def _applied(conn: sqlite3.Connection) -> dict[int, str]:
    rows = conn.execute("SELECT version, checksum FROM schema_migrations").fetchall()
    return {int(row[0]): str(row[1]) for row in rows}


def _verify(applied: dict[int, str], migrations: Sequence[Migration]) -> None:
    known = {m.version: m for m in migrations}
    for version, checksum in sorted(applied.items()):
        migration = known.get(version)
        if migration is None:
            raise MigrationError(
                f"database has migration {version:04d}, unknown to this ViceCut version "
                "(was it opened by a newer release?); refusing to start"
            )
        if migration.checksum != checksum:
            raise MigrationError(
                f"migration {migration.label} changed after it was applied (checksum mismatch); "
                "refusing to start"
            )


def _apply(conn: sqlite3.Connection, migration: Migration, clock: Clock) -> bool:
    with _transaction(conn, migration.label):
        recorded = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=?", (migration.version,)
        ).fetchone()
        if recorded is not None:  # another process got here first
            return False
        for statement in _statements(migration):
            conn.execute(statement)
        _record(conn, migration, clock)
    return True


def _record(conn: sqlite3.Connection, migration: Migration, clock: Clock) -> None:
    conn.execute(
        "INSERT INTO schema_migrations (version, name, checksum, applied_at) VALUES (?,?,?,?)",
        (migration.version, migration.name, migration.checksum, clock.now().isoformat()),
    )


def _statements(migration: Migration) -> Iterator[str]:
    """Split a script into single statements (``executescript`` would commit mid-migration)."""
    buffer = ""
    for line in migration.sql.splitlines(keepends=True):
        stripped = line.strip()
        if not buffer and (not stripped or stripped.startswith("--")):
            continue
        buffer += line
        if sqlite3.complete_statement(buffer):
            yield buffer
            buffer = ""
    if buffer.strip():
        raise MigrationError(f"migration {migration.label} ends with an unterminated statement")


@contextmanager
def _transaction(conn: sqlite3.Connection, label: str) -> Iterator[None]:
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield
        conn.execute("COMMIT")
    except sqlite3.Error as exc:
        _rollback(conn)
        raise MigrationError(f"migration {label} failed: {exc}") from exc
    except BaseException:
        _rollback(conn)
        raise


def _rollback(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        conn.execute("ROLLBACK")
