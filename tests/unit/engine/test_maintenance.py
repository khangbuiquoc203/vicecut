from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import timedelta

import pytest

from tests.fakes import FakeClock
from vicecut.application.maintenance import (
    CleanupReport,
    RecordingCleanup,
    StorageDeps,
    StorageService,
)
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.settings_sections import StorageSettings
from vicecut.domain.storage_policy import (
    RecordingRetention,
    StorageFullError,
    StorageUsage,
    StoredClip,
    StoredRecording,
)

GB = 1024**3


@dataclass
class FakeClipFiles:
    clips: list[StoredClip]
    broken: set[str] = field(default_factory=set)
    deleted: list[str] = field(default_factory=list)

    def stored_clips(self) -> Sequence[StoredClip]:
        return list(self.clips)

    def delete_clip_files(self, clip_id: str) -> None:
        if clip_id in self.broken:
            raise ExternalServiceError("file locked")
        self.deleted.append(clip_id)


@dataclass
class FakeRecordings:
    items: list[StoredRecording]
    broken: set[str] = field(default_factory=set)
    deleted: list[str] = field(default_factory=list)

    def recordings(self) -> Sequence[StoredRecording]:
        return list(self.items)

    def delete_recording(self, video_id: str) -> None:
        if video_id in self.broken:
            raise ExternalServiceError("in use")
        self.deleted.append(video_id)


@dataclass
class FakeDisk:
    other: int  # bytes that are not clip files (database, recordings, ...)
    files: FakeClipFiles

    def usage(self) -> StorageUsage:
        clips = sum(c.size_bytes for c in self.files.clips if c.clip_id not in self.files.deleted)
        return StorageUsage({"clips": clips, "other": self.other})


@dataclass
class Settings:
    storage: StorageSettings

    def current(self) -> AppSettings:
        return AppSettings(storage=self.storage)


def storage(files: FakeClipFiles, other: int, max_gb: int, keep_days: int = 30) -> StorageService:
    settings = Settings(StorageSettings(max_gb, keep_days))
    deps = StorageDeps(files, FakeDisk(other, files), settings, FakeClock())
    return StorageService(deps)


def test_storage_cleanup_deletes_per_policy_and_reports() -> None:
    now = FakeClock().now()
    files = FakeClipFiles(
        [
            StoredClip("old", "published", 2 * GB, now - timedelta(days=40)),
            StoredClip("locked", "rejected", GB, now - timedelta(days=35)),
            StoredClip("fresh", "published", GB, now - timedelta(days=1)),
            StoredClip("waiting", "pending_review", GB, now - timedelta(days=90)),
        ],
        broken={"locked"},
    )
    report = storage(files, other=0, max_gb=0).clean()
    assert files.deleted == ["old"]
    assert report == CleanupReport(deleted=("old",), freed_bytes=2 * GB, failed=("locked",))


def test_over_the_limit_a_cleanup_makes_room_and_the_status_says_so() -> None:
    now = FakeClock().now()
    files = FakeClipFiles(
        [
            StoredClip("pub", "published", 3 * GB, now - timedelta(days=2)),
            StoredClip("waiting", "pending_review", GB, now - timedelta(days=9)),
        ]
    )
    service = storage(files, other=8 * GB, max_gb=10)  # 12 GB used
    status = service.status()
    assert status.over_limit and status.freeable_bytes == 3 * GB and status.usage.total == 12 * GB
    service.ensure_room()  # deletes "pub": 9 GB left
    assert files.deleted == ["pub"] and not service.status().over_limit


def test_a_scan_waits_when_nothing_more_can_be_deleted() -> None:
    now = FakeClock().now()
    files = FakeClipFiles([StoredClip("waiting", "pending_review", 5 * GB, now)])
    with pytest.raises(StorageFullError, match=r"storage limit reached: 12\.0 GB of 10 GB"):
        storage(files, other=7 * GB, max_gb=10).ensure_room()
    assert files.deleted == []  # a clip waiting for review is never deleted
    storage(files, other=7 * GB, max_gb=0).ensure_room()  # no limit: never full


def test_recording_cleanup_skips_active_and_recent() -> None:
    clock = FakeClock()
    now = clock.now()
    recordings = FakeRecordings(
        [
            StoredRecording("done", now - timedelta(hours=3), 100),
            StoredRecording("busy", now - timedelta(hours=3), 50),
            StoredRecording("live", now - timedelta(hours=3), 10),
            StoredRecording("recent", now - timedelta(minutes=10), 10),
        ],
        broken={"busy"},
    )
    report = RecordingCleanup(recordings, RecordingRetention(), clock).run(frozenset({"live"}))
    assert recordings.deleted == ["done"]
    assert report == CleanupReport(deleted=("done",), freed_bytes=100, failed=("busy",))
