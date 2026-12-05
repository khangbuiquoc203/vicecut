"""The data folder on disk: how big each part is, and the files that belong to each clip.

A clip's files are its rendered versions (with their ``.thumb.jpg`` stills) and the footage kept
under ``work/<clip id>/`` to rewrite its hook. Folders under ``work/`` that belong to no clip are
footage a scan left behind; they are offered as ``leftover`` (the policy waits a day, so a scan
still running keeps its folder).
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.storage_policy import LEFTOVER, StorageUsage, StoredClip

# Parts of the data folder named in the usage; everything else counts as "other".
PARTS = {"clips": "clips", "work": "footage", "recordings": "recordings"}
NOT_FOOTAGE = frozenset({"settings-preview"})  # work/ folders that hold no moment footage
_EPOCH = datetime.fromtimestamp(0, UTC)


class DataFolderUsage:
    def __init__(self, data_dir: Path) -> None:
        self._dir = data_dir

    def usage(self) -> StorageUsage:
        parts = dict.fromkeys((*PARTS.values(), "other"), 0)
        if self._dir.is_dir():
            for entry in os.scandir(self._dir):
                part = PARTS.get(entry.name, "other") if entry.is_dir() else "other"
                parts[part] += _size(Path(entry.path))
        return StorageUsage(parts)


class ClipFiles:
    """``ClipFileStore`` over the clips tables and the data folder."""

    def __init__(self, db: Database, data_dir: Path) -> None:
        self._db = db
        self._work = data_dir / "work"

    def stored_clips(self) -> Sequence[StoredClip]:
        clips = self._clip_files()
        found = [self._stored(clip_id, status, paths) for clip_id, (status, paths) in clips.items()]
        return found + self._leftovers(set(clips))

    def delete_clip_files(self, clip_id: str) -> None:
        clip = self._clip_files().get(clip_id)
        paths = [p for video in (clip[1] if clip else []) for p in (video, _still(video))]
        footage = self._work / clip_id
        try:
            for path in paths:
                path.unlink(missing_ok=True)
            if footage.exists():
                shutil.rmtree(footage)
        except OSError as exc:
            raise ExternalServiceError(f"cannot delete the files of {clip_id}: {exc}") from exc

    def _clip_files(self) -> dict[str, tuple[str, list[Path]]]:
        sql = (
            "SELECT c.moment_id, c.status, c.path, v.path FROM clips c "
            "LEFT JOIN clip_versions v ON v.moment_id = c.moment_id"
        )
        with self._db.read() as conn:
            rows = conn.execute(sql).fetchall()
        clips: dict[str, tuple[str, list[Path]]] = {}
        for clip_id, status, path, version in rows:
            _status, paths = clips.setdefault(clip_id, (status, []))
            paths.extend(Path(p) for p in (path, version) if p and Path(p) not in paths)
        return clips

    def _stored(self, clip_id: str, status: str, videos: list[Path]) -> StoredClip:
        files = [*videos, *(_still(v) for v in videos), self._work / clip_id]
        return StoredClip(clip_id, status, sum(map(_size, files)), _newest(files))

    def _leftovers(self, clip_ids: set[str]) -> list[StoredClip]:
        if not self._work.is_dir():
            return []
        folders = [
            Path(e.path)
            for e in os.scandir(self._work)
            if e.is_dir() and e.name not in clip_ids and e.name not in NOT_FOOTAGE
        ]
        return [StoredClip(f.name, LEFTOVER, _size(f), _newest([f])) for f in folders]


def _still(video: Path) -> Path:
    return video.with_suffix(".thumb.jpg")


def _files(path: Path) -> Iterable[Path]:
    if path.is_file():
        yield path
    elif path.is_dir():
        yield from (p for p in path.rglob("*") if p.is_file())


def _size(path: Path) -> int:
    return sum(info.st_size for info in _stats(path))


def _newest(paths: Iterable[Path]) -> datetime:
    stamps = [info.st_mtime for path in paths for info in _stats(path)]
    return datetime.fromtimestamp(max(stamps), UTC) if stamps else _EPOCH


def _stats(path: Path) -> list[os.stat_result]:
    """A file that vanished meanwhile (a scan cleaning up) is skipped."""
    found: list[os.stat_result] = []
    for file in _files(path):
        try:
            found.append(file.stat())
        except OSError:
            continue
    return found
