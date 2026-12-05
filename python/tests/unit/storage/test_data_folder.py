"""The data folder adapters on a real (temporary) folder and database."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.storage.data_folder import ClipFiles, DataFolderUsage
from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.domain.storage_policy import LEFTOVER


def write(path: Path, size: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


@pytest.fixture
def folder(tmp_path: Path) -> tuple[Path, Database]:
    db = Database(tmp_path / "vicecut.db", FakeClock())
    db.migrate()
    video = write(tmp_path / "clips" / "c1.mp4", 100)
    write(tmp_path / "clips" / "c1.thumb.jpg", 10)
    write(tmp_path / "work" / "c1" / "clip_hd.mp4", 1000)
    write(tmp_path / "work" / "gone" / "clip_hd.mp4", 500)  # a scan cut short
    write(tmp_path / "work" / "settings-preview" / "frame.png", 7)
    write(tmp_path / "recordings" / "v1" / "seg.ts", 50)
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO clips (moment_id, path, duration_s, layout, viral_score, hook, caption, "
            "hashtags, category, reason, status) VALUES (?, ?, 30, 'blur', 7, 'h', 'c', '[]', "
            "'funny', 'r', 'published')",
            ("c1", str(video)),
        )
    return tmp_path, db


def test_each_part_of_the_data_folder_is_measured(folder: tuple[Path, Database]) -> None:
    root, _db = folder
    parts = DataFolderUsage(root).usage().parts
    assert (parts["clips"], parts["footage"], parts["recordings"]) == (110, 1507, 50)
    assert parts["other"] > 0  # the database


def test_a_clip_owns_its_video_still_and_footage_and_leftovers_are_found(
    folder: tuple[Path, Database],
) -> None:
    root, db = folder
    stored = {c.clip_id: c for c in ClipFiles(db, root).stored_clips()}
    assert set(stored) == {"c1", "gone"}  # settings-preview is not footage
    assert (stored["c1"].status, stored["c1"].size_bytes) == ("published", 1110)
    assert (stored["gone"].status, stored["gone"].size_bytes) == (LEFTOVER, 500)


def test_deleting_a_clip_removes_its_files_but_keeps_its_record(
    folder: tuple[Path, Database],
) -> None:
    root, db = folder
    files = ClipFiles(db, root)
    files.delete_clip_files("c1")
    files.delete_clip_files("gone")
    assert (
        not (root / "clips" / "c1.mp4").exists() and not (root / "clips" / "c1.thumb.jpg").exists()
    )
    assert not (root / "work" / "c1").exists() and not (root / "work" / "gone").exists()
    assert [c.size_bytes for c in files.stored_clips()] == [0]  # the clip is still listed
