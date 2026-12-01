"""Per-source statistics: proposed, passed the AI, approved, rejected."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.storage.sqlite import Database
from vicecut.adapters.storage.sqlite.studio_queries import SqliteStudioQueries


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "db.sqlite", FakeClock())
    database.migrate()
    return database


def add(db: Database, moment_id: str, sources: list[str], status: str, reason: str = "",
        clip: str | None = None) -> None:  # fmt: skip
    signals = {f"score.{s}": 0.7 for s in sources} | {"peak_s": 10.0, "heatmap_value": 0.9}
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO moments (id, video_id, channel_name, start_t, end_t, chat_score, signals,"
            " status, reason, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (moment_id, "v", "C", 0, 60, 0.5, json.dumps(signals), status, reason, "2026-01-01"),
        )
        if clip is not None:
            conn.execute(
                "INSERT INTO clips (moment_id, path, duration_s, layout, viral_score, hook,"
                " caption, hashtags, category, reason, status) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (moment_id, "p.mp4", 30.0, "blur_background", 8, "h", "c", "", "x", "r", clip),
            )


def test_each_source_counts_its_regions_and_what_became_of_them(db: Database) -> None:
    add(db, "a", ["chat", "comments"], "rendered", clip="approved")
    add(db, "b", ["chat"], "rendered", clip="rejected")
    add(db, "c", ["loudness"], "rejected", "score 3: dull")
    add(db, "d", ["loudness"], "rejected", "not among the best 2 clips (AI score 7)")
    add(db, "e", ["comments", "loudness"], "rendered", clip="published")
    add(db, "f", ["chat"], "failed", "boom")
    stats = {s.source: s for s in SqliteStudioQueries(db).moment_source_quality()}
    assert set(stats) == {"chat", "comments", "loudness"}  # peak_s and heatmap_value are no sources
    chat, comments, loud = stats["chat"], stats["comments"], stats["loudness"]
    assert (chat.proposed, chat.passed_ai, chat.approved, chat.rejected) == (3, 2, 1, 1)
    assert (comments.proposed, comments.passed_ai, comments.approved) == (2, 2, 2)
    # loudness: one below the threshold, one cut only by best-N (it passed), one published
    assert (loud.proposed, loud.passed_ai, loud.approved, loud.rejected) == (3, 2, 1, 0)


def test_no_scans_means_no_rows(db: Database) -> None:
    assert SqliteStudioQueries(db).moment_source_quality() == []
