"""SQLite connections for production: WAL, foreign keys, busy timeout, one connection per thread.

Thread-safety choice: every thread (engine sessions, job workers, web request threads) gets its
own connection, created lazily and reused for the thread's lifetime. With WAL, readers never
block the writer and vice versa, and SQLite itself serialises writers; ``busy_timeout`` makes a
second writer wait instead of failing, and write transactions start with ``BEGIN IMMEDIATE``
so a reader-turned-writer can never deadlock on lock upgrade. Connections of finished threads
are closed the next time a new thread connects, so short-lived threads do not leak handles.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from vicecut.adapters.storage.sqlite.migrator import apply_migrations, packaged_migrations
from vicecut.application.ports import Clock
from vicecut.domain.errors import ExternalServiceError

BUSY_TIMEOUT_MS = 5000
_PRAGMAS = (
    f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}",
    "PRAGMA foreign_keys=ON",
    "PRAGMA journal_mode=WAL",
)


class StorageError(ExternalServiceError):
    """The SQLite database failed (cannot open, locked for too long, constraint, I/O...)."""


def open_connection(path: Path) -> sqlite3.Connection:
    """A new connection in explicit-transaction mode with the production pragmas applied.

    ``check_same_thread=False`` only so ``Database.close`` may close it from another thread;
    each connection is otherwise used by the thread that opened it.
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(
            path, timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None, check_same_thread=False
        )
    except (OSError, sqlite3.Error) as exc:
        raise StorageError(f"cannot open database {path}: {exc}") from exc
    try:
        for pragma in _PRAGMAS:
            conn.execute(pragma)
    except sqlite3.Error as exc:
        conn.close()
        raise StorageError(f"cannot configure database {path}: {exc}") from exc
    conn.row_factory = sqlite3.Row
    return conn


class Database:
    """Connection factory and transaction boundary for the SQLite repositories."""

    def __init__(self, path: Path, clock: Clock) -> None:
        self._path = path
        self._clock = clock
        self._lock = threading.Lock()
        self._connections: dict[threading.Thread, sqlite3.Connection] = {}
        self._closed = False

    @property
    def path(self) -> Path:
        return self._path

    @property
    def open_connections(self) -> int:
        with self._lock:
            return len(self._connections)

    def migrate(self) -> tuple[int, ...]:
        """Apply pending packaged migrations; returns the versions applied now."""
        conn = open_connection(self._path)
        try:
            return apply_migrations(conn, packaged_migrations(), self._clock)
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Write transaction: commit on success, roll back on any error.

        Nested use in the same thread joins the outer transaction.
        """
        with self._unit("BEGIN IMMEDIATE") as conn:
            yield conn

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        """Read-only snapshot (deferred transaction: never takes the write lock)."""
        with self._unit("BEGIN") as conn:
            yield conn

    def close(self) -> None:
        """Close every connection; the database cannot be used afterwards."""
        with self._lock:
            self._closed = True
            connections = list(self._connections.values())
            self._connections.clear()
        for conn in connections:
            conn.close()

    @contextmanager
    def _unit(self, begin: str) -> Iterator[sqlite3.Connection]:
        conn = self._connection()
        if conn.in_transaction:
            yield conn
            return
        try:
            conn.execute(begin)
            yield conn
            conn.execute("COMMIT")
        except sqlite3.Error as exc:
            _rollback(conn)
            raise StorageError(f"database {self._path.name}: {exc}") from exc
        except BaseException:
            _rollback(conn)
            raise

    def _connection(self) -> sqlite3.Connection:
        thread = threading.current_thread()
        with self._lock:
            self._ensure_open()
            existing = self._connections.get(thread)
        if existing is not None:
            return existing
        conn = open_connection(self._path)  # outside the lock: may wait on busy_timeout
        with self._lock:
            if self._closed:
                conn.close()
            self._ensure_open()
            self._close_finished_threads()
            self._connections[thread] = conn
        return conn

    def _ensure_open(self) -> None:
        if self._closed:
            raise StorageError(f"database {self._path.name} is closed")

    def _close_finished_threads(self) -> None:
        for thread in [t for t in self._connections if not t.is_alive()]:
            self._connections.pop(thread).close()


def _rollback(conn: sqlite3.Connection) -> None:
    with suppress(sqlite3.Error):
        if conn.in_transaction:
            conn.execute("ROLLBACK")
