"""Connection setup and thread-safe transactions of ``Database``."""

import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from tests.fakes import FakeClock, make_stream
from vicecut.adapters.storage.sqlite import Database, SqliteStore, StorageError
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import MomentCandidate, TimeWindow


@pytest.fixture
def db(tmp_path: Path) -> Iterator[Database]:
    database = Database(tmp_path / "db.sqlite", FakeClock())
    database.migrate()
    yield database
    database.close()


def run_in_threads(count: int, work: Callable[[int], None]) -> list[BaseException]:
    errors: list[BaseException] = []

    def target(n: int) -> None:
        try:
            work(n)
        except BaseException as exc:  # collected and asserted by the test
            errors.append(exc)

    threads = [threading.Thread(target=target, args=(n,)) for n in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return errors


def insert_event(db: Database, name: str) -> None:
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO events_log (ts, name, payload) VALUES (?, ?, '{}')",
            ("2026-11-21T12:00:00+00:00", name),
        )


def event_count(db: Database) -> int:
    with db.read() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM events_log").fetchone()[0])


class TestPragmas:
    def test_wal_foreign_keys_and_busy_timeout(self, db: Database) -> None:
        with db.read() as conn:
            assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
            assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000

    def test_every_thread_gets_a_configured_connection(self, db: Database) -> None:
        seen: list[tuple[int, int]] = []

        def work(_: int) -> None:
            with db.read() as conn:
                fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
                timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
            seen.append((fk, timeout))

        assert run_in_threads(3, work) == []
        assert seen == [(1, 5000)] * 3

    def test_path_is_exposed(self, db: Database, tmp_path: Path) -> None:
        assert db.path == tmp_path / "db.sqlite"


class TestTransactions:
    def test_commit(self, db: Database) -> None:
        insert_event(db, "a")
        assert event_count(db) == 1

    def test_rollback_on_error_and_reraise(self, db: Database) -> None:
        with pytest.raises(ValueError, match="boom"), db.transaction() as conn:
            conn.execute("INSERT INTO events_log (ts, name) VALUES ('t', 'x')")
            raise ValueError("boom")
        assert event_count(db) == 0

    def test_sqlite_errors_become_storage_errors(self, db: Database) -> None:
        with pytest.raises(StorageError) as info, db.transaction() as conn:
            conn.execute("INSERT INTO no_such_table VALUES (1)")
        assert isinstance(info.value, ExternalServiceError)

    def test_nested_transaction_joins_the_outer_one(self, db: Database) -> None:
        with pytest.raises(RuntimeError), db.transaction():
            insert_event(db, "inner")
            raise RuntimeError
        assert event_count(db) == 0

    def test_unopenable_path_is_a_storage_error(self, tmp_path: Path) -> None:
        database = Database(tmp_path, FakeClock())  # a directory, not a file
        with pytest.raises(StorageError):
            database.migrate()

    def test_closed_database_cannot_be_used(self, tmp_path: Path) -> None:
        database = Database(tmp_path / "db.sqlite", FakeClock())
        database.migrate()
        insert_event(database, "a")
        database.close()
        with pytest.raises(StorageError):
            insert_event(database, "b")


class TestConcurrency:
    def test_concurrent_writes_from_threads(self, db: Database) -> None:
        def work(n: int) -> None:
            for i in range(25):
                insert_event(db, f"t{n}-{i}")

        assert run_in_threads(8, work) == []
        assert event_count(db) == 200

    def test_connections_of_finished_threads_are_released(self, db: Database) -> None:
        assert run_in_threads(4, lambda n: insert_event(db, str(n))) == []
        insert_event(db, "main")  # opening a connection here prunes the dead threads'
        assert db.open_connections == 1

    def test_store_saves_moments_from_many_threads(self, tmp_path: Path) -> None:
        store = SqliteStore(tmp_path / "store.db", FakeClock())

        def work(n: int) -> None:
            for i in range(10):
                window = TimeWindow(i * 100, i * 100 + 30)
                store.save_moment(MomentCandidate(f"m{n}-{i}", make_stream(f"v{n}"), window, 0.5))

        assert run_in_threads(6, work) == []
        assert sum(store.counts()["moments"].values()) == 60
