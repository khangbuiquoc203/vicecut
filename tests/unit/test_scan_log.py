"""The SQLite record of finished scans."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from tests.fakes import FakeClock
from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.adapters.storage.sqlite.scan_log import SqliteScanLog
from vicecut.domain.scanned_videos import ScannedVideo

AT = datetime(2026, 11, 29, 14, 0, tzinfo=UTC)


def test_a_finished_scan_is_found_again(tmp_path: Path) -> None:
    db = Database(tmp_path / "db.sqlite", FakeClock())
    db.migrate()
    log = SqliteScanLog(db)
    assert log.find("pqUB-DF_9yA") is None
    log.record(ScannedVideo("pqUB-DF_9yA", "GTA 6 #2", 5, AT))
    assert log.find("pqUB-DF_9yA") == ScannedVideo("pqUB-DF_9yA", "GTA 6 #2", 5, AT)
