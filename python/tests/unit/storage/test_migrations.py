"""Migration runner: fresh DB, legacy DB (pre-migration schema), idempotency, tampering."""

import sqlite3
from pathlib import Path

import pytest

from tests.fakes import FakeClock, make_stream
from vicecut.adapters.storage.sqlite import (
    Database,
    Migration,
    MigrationError,
    SqliteStore,
    apply_migrations,
    packaged_migrations,
)
from vicecut.domain.errors import ConfigError
from vicecut.domain.models import LayoutKind, MomentCandidate, RenderedClip, TimeWindow, Verdict

# The schema every DB had before migrations existed (copied from the old ``sqlite.py``).
OLD_SCHEMA = """
CREATE TABLE IF NOT EXISTS moments (
    id TEXT PRIMARY KEY, video_id TEXT NOT NULL, channel_name TEXT NOT NULL,
    start_t REAL NOT NULL, end_t REAL NOT NULL, chat_score REAL NOT NULL,
    signals TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS moments_video ON moments(video_id);
CREATE TABLE IF NOT EXISTS clips (
    moment_id TEXT PRIMARY KEY, path TEXT NOT NULL, duration_s REAL NOT NULL, layout TEXT NOT NULL,
    viral_score INTEGER NOT NULL, hook TEXT NOT NULL, caption TEXT NOT NULL,
    hashtags TEXT NOT NULL, category TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS publications (
    id TEXT PRIMARY KEY, moment_id TEXT NOT NULL, account TEXT NOT NULL, clip_path TEXT NOT NULL,
    caption TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
    published_at TEXT, remote_ref TEXT, error TEXT
);
CREATE INDEX IF NOT EXISTS publications_status ON publications(status);
"""

LEGACY_ROWS = """
INSERT INTO moments VALUES ('m1','vid1','Streamer vid1',10,50,0.7,'{}','rendered','',
    '2026-11-01T10:00:00+00:00');
INSERT INTO moments VALUES ('m2','vid1','Streamer vid1',90,130,0.9,'{}','rendered','',
    '2026-11-01T10:05:00+00:00');
INSERT INTO clips VALUES ('m1','clips/m1.mp4',40,'blur_background',8,'Hook 1','c','[]','x','r');
INSERT INTO clips VALUES ('m2','clips/m2.mp4',40,'blur_background',7,'Hook 2','c','[]','x','r');
INSERT INTO publications VALUES ('p1','m1','acc','clips/m1.mp4','c','published',
    '2026-11-01T11:00:00+00:00','2026-11-01T11:00:00+00:00','ref',NULL);
"""

NEW_TABLES = {
    "channels",
    "clip_versions",
    "jobs",
    "accounts",
    "settings",
    "events_log",
    "sessions_history",
    "settings_history",
}

ALL_VERSIONS = tuple(m.version for m in packaged_migrations())


def tables(path: Path) -> set[str]:
    with sqlite3.connect(path) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {r[0] for r in rows}


def query(path: Path, sql: str) -> list[tuple[object, ...]]:
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def make_legacy_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(OLD_SCHEMA + LEGACY_ROWS)
    conn.close()


def migrate(path: Path, clock: FakeClock | None = None) -> tuple[int, ...]:
    db = Database(path, clock or FakeClock())
    try:
        return db.migrate()
    finally:
        db.close()


class TestFreshDatabase:
    def test_applies_every_migration_and_records_it(self, tmp_path: Path) -> None:
        clock = FakeClock()
        path = tmp_path / "sub" / "fresh.db"
        assert migrate(path, clock) == ALL_VERSIONS
        assert {"moments", "clips", "publications", "schema_migrations"} | NEW_TABLES <= tables(
            path
        )
        expected = [(m.version, m.name, m.checksum) for m in packaged_migrations()]
        rows = query(path, "SELECT version, name, checksum, applied_at FROM schema_migrations")
        assert [r[:3] for r in rows] == expected
        assert {r[3] for r in rows} == {clock.now().isoformat()}

    def test_second_run_is_a_no_op(self, tmp_path: Path) -> None:
        path = tmp_path / "db.sqlite"
        migrate(path)
        assert migrate(path) == ()
        assert query(path, "SELECT COUNT(*) FROM schema_migrations") == [(len(ALL_VERSIONS),)]

    def test_init_matches_the_legacy_schema(self, tmp_path: Path) -> None:
        fresh, legacy = tmp_path / "fresh.db", tmp_path / "legacy.db"
        conn = sqlite3.connect(fresh)
        apply_migrations(conn, packaged_migrations()[:1], FakeClock())
        conn.close()
        make_legacy_db(legacy)
        for table in ("moments", "clips", "publications"):
            sql = f"PRAGMA table_info({table})"
            assert query(fresh, sql) == query(legacy, sql)
        index_sql = "SELECT name FROM sqlite_master WHERE type='index' AND sql IS NOT NULL"
        assert sorted(query(fresh, index_sql)) == sorted(query(legacy, index_sql))


class TestLegacyDatabase:
    def test_rows_are_kept_and_init_is_marked_applied(self, tmp_path: Path) -> None:
        path = tmp_path / "vicecut.db"
        make_legacy_db(path)
        assert migrate(path) == ALL_VERSIONS[1:]
        assert query(path, "SELECT version FROM schema_migrations ORDER BY version") == [
            (v,) for v in ALL_VERSIONS
        ]
        assert query(path, "SELECT id FROM moments ORDER BY id") == [("m1",), ("m2",)]
        assert query(path, "SELECT id, status FROM publications") == [("p1", "published")]
        assert tables(path) >= NEW_TABLES

    def test_clip_status_is_backfilled_from_publications(self, tmp_path: Path) -> None:
        path = tmp_path / "vicecut.db"
        make_legacy_db(path)
        migrate(path)
        rows = query(path, "SELECT moment_id, status FROM clips ORDER BY moment_id")
        assert rows == [("m1", "published"), ("m2", "rendered")]

    def test_store_keeps_working_on_a_migrated_legacy_db(self, tmp_path: Path) -> None:
        path = tmp_path / "vicecut.db"
        make_legacy_db(path)
        store = SqliteStore(path, FakeClock())
        summaries = store.clip_summaries()
        assert [(s.moment_id, s.hook, s.published) for s in summaries] == [
            ("m1", "Hook 1", True),
            ("m2", "Hook 2", False),
        ]
        assert store.counts()["publications"] == {"published": 1}

    def test_partial_legacy_db_gets_missing_tables(self, tmp_path: Path) -> None:
        path = tmp_path / "partial.db"
        moments_only = OLD_SCHEMA.split("CREATE TABLE IF NOT EXISTS clips", maxsplit=1)[0]
        conn = sqlite3.connect(path)
        conn.executescript(moments_only + LEGACY_ROWS.split("INSERT INTO clips", maxsplit=1)[0])
        conn.close()
        assert migrate(path) == ALL_VERSIONS
        assert {"clips", "publications"} <= tables(path)
        assert query(path, "SELECT COUNT(*) FROM moments") == [(2,)]


class TestIntegrity:
    def test_tampered_checksum_refuses_to_start(self, tmp_path: Path) -> None:
        path = tmp_path / "db.sqlite"
        migrate(path)
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE schema_migrations SET checksum='bad' WHERE version=1")
        with pytest.raises(MigrationError, match="0001") as info:
            migrate(path)
        assert isinstance(info.value, ConfigError)
        with pytest.raises(MigrationError):
            SqliteStore(path, FakeClock())

    def test_database_newer_than_the_code_is_refused(self, tmp_path: Path) -> None:
        path = tmp_path / "db.sqlite"
        migrate(path)
        with sqlite3.connect(path) as conn:
            conn.execute(
                "INSERT INTO schema_migrations VALUES (99, 'future', 'x', '2027-01-01T00:00:00')"
            )
        with pytest.raises(MigrationError, match="99"):
            migrate(path)

    def test_failed_migration_is_rolled_back(self, tmp_path: Path) -> None:
        conn = sqlite3.connect(tmp_path / "db.sqlite", isolation_level=None)
        good = Migration(1, "good", "CREATE TABLE a (x INTEGER);")
        bad = Migration(2, "bad", "CREATE TABLE b (x INTEGER);\nINSERT INTO missing VALUES (1);")
        with pytest.raises(MigrationError, match="0002_bad"):
            apply_migrations(conn, (good, bad), FakeClock())
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        versions = conn.execute("SELECT version FROM schema_migrations").fetchall()
        conn.close()
        assert "a" in names and "b" not in names
        assert versions == [(1,)]

    def test_statements_with_comments_and_trigger_bodies(self, tmp_path: Path) -> None:
        sql = (
            "-- leading comment; with a semicolon\n"
            "CREATE TABLE t (x INTEGER);\n"
            "CREATE TABLE log (x INTEGER);\n"
            "CREATE TRIGGER t_ins AFTER INSERT ON t BEGIN\n"
            "  INSERT INTO log VALUES (NEW.x);\n"
            "END;\n"
            "INSERT INTO t VALUES (7); -- trailing comment\n"
        )
        conn = sqlite3.connect(tmp_path / "db.sqlite", isolation_level=None)
        apply_migrations(conn, (Migration(1, "trigger", sql),), FakeClock())
        assert conn.execute("SELECT x FROM log").fetchall() == [(7,)]
        conn.close()

    def test_unterminated_statement_is_rejected(self, tmp_path: Path) -> None:
        conn = sqlite3.connect(tmp_path / "db.sqlite", isolation_level=None)
        with pytest.raises(MigrationError, match="unterminated"):
            apply_migrations(conn, (Migration(1, "x", "CREATE TABLE t (x)"),), FakeClock())
        conn.close()


class TestMigrationFiles:
    def test_packaged_migrations_are_numbered_from_one(self) -> None:
        found = [(m.version, m.name) for m in packaged_migrations()]
        assert [v for v, _ in found] == list(ALL_VERSIONS)
        assert [n for _, n in found][:3] == ["init", "production", "settings_history"]

    def test_checksum_ignores_line_endings(self) -> None:
        unix = Migration(1, "x", "CREATE TABLE t (x);\n")
        windows = Migration(1, "x", "CREATE TABLE t (x);\r\n")
        assert unix.checksum == windows.checksum
        assert unix.checksum != Migration(1, "x", "CREATE TABLE u (x);\n").checksum

    @pytest.mark.parametrize("version", [0, -1])
    def test_version_must_be_positive(self, version: int) -> None:
        with pytest.raises(MigrationError):
            Migration(version, "x", "SELECT 1;")


class TestProductionSchema:
    def test_clip_versions_need_an_existing_clip(self, tmp_path: Path) -> None:
        path = tmp_path / "db.sqlite"
        migrate(path)
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO clip_versions (moment_id, n, path, layout, hook, duration_s, "
                "created_at) VALUES ('nope', 1, 'p', 'l', 'h', 10, 't')"
            )
        conn.close()

    def test_resaving_a_clip_keeps_its_versions(self, tmp_path: Path) -> None:
        path = tmp_path / "db.sqlite"
        store = SqliteStore(path, FakeClock())
        store.save_moment(MomentCandidate("m1", make_stream(), TimeWindow(0, 30), 0.8))
        clip = RenderedClip("m1", Path("clips/m1.mp4"), 30, LayoutKind.BLUR_BACKGROUND)
        verdict = Verdict(7, "Hook", "c", (), "x", "r")
        store.save_clip(clip, verdict)
        with sqlite3.connect(path) as conn:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute(
                "INSERT INTO clip_versions (moment_id, n, path, layout, hook, duration_s, "
                "created_at) VALUES ('m1', 1, 'clips/m1/v1.mp4', 'blur_background', 'Hook', 30, "
                "'2026-11-21T12:00:00+00:00')"
            )
        store.save_clip(clip, verdict)
        assert query(path, "SELECT moment_id, n FROM clip_versions") == [("m1", 1)]
        assert query(path, "SELECT status FROM clips") == [("rendered",)]

    def test_settings_is_a_single_row(self, tmp_path: Path) -> None:
        path = tmp_path / "db.sqlite"
        migrate(path)
        conn = sqlite3.connect(path)
        conn.execute("INSERT INTO settings (id, json, version) VALUES (1, '{}', 0)")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO settings (id, json, version) VALUES (2, '{}', 0)")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE settings SET json='not json' WHERE id=1")
        conn.close()

    def test_retention_indexes_exist(self, tmp_path: Path) -> None:
        path = tmp_path / "db.sqlite"
        migrate(path)
        indexes = {r[0] for r in query(path, "SELECT name FROM sqlite_master WHERE type='index'")}
        assert {"events_log_ts", "jobs_status", "channels_status", "clips_status"} <= indexes
