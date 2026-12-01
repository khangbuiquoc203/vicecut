from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import timedelta

from tests.fakes import FakeClock
from vicecut.application.maintenance import CleanupReport, RecordingCleanup, StorageCleanup
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.storage_policy import (
    RecordingRetention,
    StoragePolicy,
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


def test_storage_cleanup_deletes_per_policy_and_reports() -> None:
    clock = FakeClock()
    now = clock.now()
    files = FakeClipFiles(
        [
            StoredClip("old", "published", 2 * GB, now - timedelta(days=40)),
            StoredClip("locked", "rejected", GB, now - timedelta(days=35)),
            StoredClip("fresh", "published", GB, now - timedelta(days=1)),
            StoredClip("waiting", "pending_review", GB, now - timedelta(days=90)),
        ],
        broken={"locked"},
    )
    report = StorageCleanup(files, StoragePolicy(keep_days=30), clock).run()
    assert files.deleted == ["old"]
    assert report == CleanupReport(deleted=("old",), freed_bytes=2 * GB, failed=("locked",))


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
