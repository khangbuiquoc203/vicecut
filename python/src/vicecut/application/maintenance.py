"""Maintenance use cases: keep the data folder within the storage limit (``StoragePolicy``).

``StorageService`` measures the data folder, deletes what the policy no longer keeps (on a timer
and on request), and stops new scans while the folder is still over the limit after a cleanup.
The settings are read on every call, so a new limit applies at once.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from vicecut.application.ports import Clock, SettingsProvider
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.storage_policy import (
    GB,
    RecordingRetention,
    StorageFullError,
    StoragePolicy,
    StorageUsage,
    StoredClip,
    StoredRecording,
)

log = logging.getLogger(__name__)


class ClipFileStore(Protocol):
    """Rendered clip files on disk (``data/clips/<clip_id>/``)."""

    def stored_clips(self) -> Sequence[StoredClip]: ...

    def delete_clip_files(self, clip_id: str) -> None:
        """Delete every file of the clip; raises ``ExternalServiceError`` on failure."""


class RecordingFileStore(Protocol):
    """Live recordings on disk (``data/recordings/<video_id>/``); see ``SegmentRecorder``."""

    def recordings(self) -> Sequence[StoredRecording]: ...

    def delete_recording(self, video_id: str) -> None:
        """Delete all runs of a recording; raises ``ExternalServiceError`` on failure."""


@dataclass(frozen=True, slots=True)
class CleanupReport:
    deleted: tuple[str, ...] = ()
    freed_bytes: int = 0
    failed: tuple[str, ...] = ()


class DiskUsage(Protocol):
    """How much of the disk the data folder takes, per part."""

    def usage(self) -> StorageUsage: ...


@dataclass(frozen=True, slots=True)
class StorageStatus:
    usage: StorageUsage
    limit_bytes: int  # 0: no limit
    keep_days: int  # 0: finished clips keep their files
    freeable_bytes: int  # what a cleanup could delete if it had to

    @property
    def over_limit(self) -> bool:
        return self.limit_bytes > 0 and self.usage.total > self.limit_bytes


@dataclass(frozen=True, slots=True)
class StorageDeps:
    files: ClipFileStore
    disk: DiskUsage
    settings: SettingsProvider
    clock: Clock


class StorageService:
    def __init__(self, deps: StorageDeps) -> None:
        self._deps = deps

    def status(self) -> StorageStatus:
        policy, now = self._policy(), self._deps.clock.now()
        freeable = sum(
            c.size_bytes for c in self._deps.files.stored_clips() if policy.is_deletable(c, now)
        )
        usage = self._deps.disk.usage()
        return StorageStatus(usage, policy.quota_bytes, policy.keep_days, freeable)

    def clean(self) -> CleanupReport:
        """Deletes the files the policy no longer keeps (too old, or over the limit)."""
        used = self._deps.disk.usage().total
        doomed = self._policy().clips_to_delete(
            self._deps.files.stored_clips(), used, self._deps.clock.now()
        )
        items = [(c.clip_id, c.size_bytes) for c in doomed]
        return _delete_all(items, self._deps.files.delete_clip_files)

    def ensure_room(self) -> None:
        """Before a scan: over the limit, clean up first; still over, the scan waits."""
        policy = self._policy()
        if not policy.over(self._deps.disk.usage().total):
            return
        self.clean()
        used = self._deps.disk.usage().total
        if policy.over(used):
            raise StorageFullError(
                f"storage limit reached: {used / GB:.1f} GB of {policy.quota_bytes / GB:.0f} GB "
                "used and nothing more can be deleted. Free some space or raise the limit in "
                "Settings > Storage."
            )

    def _policy(self) -> StoragePolicy:
        storage = self._deps.settings.current().storage
        return StoragePolicy(storage.keep_days, storage.max_gb * GB)


class RecordingCleanup:
    """Deletes live recordings whose session ended more than the grace period ago."""

    def __init__(
        self, store: RecordingFileStore, retention: RecordingRetention, clock: Clock
    ) -> None:
        self._store = store
        self._retention = retention
        self._clock = clock

    def run(self, active_video_ids: frozenset[str]) -> CleanupReport:
        doomed = self._retention.recordings_to_delete(
            self._store.recordings(), active_video_ids, self._clock.now()
        )
        items = [(r.video_id, r.size_bytes) for r in doomed]
        return _delete_all(items, self._store.delete_recording)


def _delete_all(items: Sequence[tuple[str, int]], delete: Callable[[str], None]) -> CleanupReport:
    """Delete each (id, size); one failure is logged and reported, the rest still run."""
    deleted: list[str] = []
    failed: list[str] = []
    freed = 0
    for item_id, size in items:
        try:
            delete(item_id)
        except ExternalServiceError as exc:
            log.warning("cleanup of %s failed: %s", item_id, exc)
            failed.append(item_id)
            continue
        deleted.append(item_id)
        freed += size
    return CleanupReport(tuple(deleted), freed, tuple(failed))
