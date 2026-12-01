"""Maintenance use cases: keep disk usage within the ``StoragePolicy``.

The file-store ports are defined here: nothing else uses them yet.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from vicecut.application.ports import Clock
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.storage_policy import (
    RecordingRetention,
    StoragePolicy,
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


class StorageCleanup:
    """Deletes finished clips that the policy no longer keeps (age or quota)."""

    def __init__(self, store: ClipFileStore, policy: StoragePolicy, clock: Clock) -> None:
        self._store = store
        self._policy = policy
        self._clock = clock

    def run(self) -> CleanupReport:
        doomed = self._policy.clips_to_delete(self._store.stored_clips(), self._clock.now())
        items = [(c.clip_id, c.size_bytes) for c in doomed]
        return _delete_all(items, self._store.delete_clip_files)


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
