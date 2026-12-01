"""The one place that starts a scan or a video search, so the same work never runs twice at once.

Before, "Scan a video" with the same link twice ran two scans side by side (twice the GPU, the
same clips twice), and a scan started from a link left that video waiting in Discover, where it
was scanned again. Here a request for a video that is already being scanned (queued or running)
gets that job back, and a scan of a video Discover knows marks it scanned.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from vicecut.application.ports import Clock, JobParams, JobRecord
from vicecut.application.ports.videos import FoundVideoStore, JobSubmitter
from vicecut.domain.errors import DomainError, NotFoundError
from vicecut.domain.scanned_videos import youtube_video_id

SCAN_VOD = "scan_vod"  # the job kind of ``use_cases.job_handlers.ScanVodJob``
FIND_VIDEOS = "find_videos"


class ActiveJobs(Protocol):
    def unfinished(self) -> Sequence[JobRecord]:
        """Jobs still queued or running."""
        ...


class Room(Protocol):
    def ensure_room(self) -> None:
        """Raises ``StorageFullError`` when the data folder is full (``StorageService``)."""
        ...


class NoLimit:
    def ensure_room(self) -> None:
        """Always room (no storage limit wired in)."""


@dataclass(frozen=True, slots=True)
class ScanRequest:
    url: str
    max_clips: int | None = None  # None: aim for ``videos.clips_per_hour``
    title: str = ""  # names the job in Studio
    found_id: str = ""  # the Discover video it came from (else the link's video id)


@dataclass(frozen=True, slots=True)
class JobStarted:
    job_id: str
    existing: bool  # the same work was already queued or running: this is that job


@dataclass(frozen=True, slots=True)
class JobRequestDeps:
    jobs: JobSubmitter
    active: ActiveJobs
    found: FoundVideoStore
    clock: Clock
    room: Room = field(default_factory=NoLimit)  # a full data folder stops new scans


class JobRequests:
    def __init__(self, deps: JobRequestDeps) -> None:
        self._jobs = deps.jobs
        self._active = deps.active
        self._found = deps.found
        self._clock = deps.clock
        self._room = deps.room
        self._lock = threading.Lock()  # two clicks at once still make one job

    def scan(self, request: ScanRequest) -> JobStarted:
        key = video_key(request.url)
        with self._lock:
            running = self._running(SCAN_VOD, lambda p: video_key(p.get("url", "")) == key)
            if running is not None:
                return JobStarted(running, existing=True)
            self._room.ensure_room()
            job_id = self._jobs.submit(SCAN_VOD, _scan_params(request))
        self._mark_scanned(request.found_id or key)
        return JobStarted(job_id, existing=False)

    def search(self) -> JobStarted:
        """A search now, unless one is already queued or running."""
        with self._lock:
            running = self._running(FIND_VIDEOS, lambda _params: True)
            if running is not None:
                return JobStarted(running, existing=True)
            return JobStarted(self._jobs.submit(FIND_VIDEOS, {}), existing=False)

    def _running(self, kind: str, same: Callable[[JobParams], bool]) -> str | None:
        for record in self._active.unfinished():
            if record.job.kind == kind and same(record.params):
                return record.job.id
        return None

    def _mark_scanned(self, video_id: str) -> None:
        try:
            video = self._found.get(video_id)
        except NotFoundError:  # not a video Discover found
            return
        self._found.save(video.scanned(self._clock.now()))


def video_key(url: str) -> str:
    """The YouTube video id, so two links to one video match; any other link as written."""
    try:
        return youtube_video_id(url)
    except DomainError:
        return url.strip()


def _scan_params(request: ScanRequest) -> dict[str, str]:
    params = {"url": request.url.strip()}
    params |= {"title": request.title} if request.title else {}
    params |= {"max_clips": str(request.max_clips)} if request.max_clips else {}
    return params
