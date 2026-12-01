"""The GTA VI video search wired into Studio (ADR 0008): the services, the job and the timer.

The search job needs to start scan jobs (the autopilot), but the job runner is built from the
handlers, so the service gets a submitter that is bound to the runner once it exists.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from vicecut.application.job_requests import JobRequestDeps, JobRequests, Room
from vicecut.application.ports import Clock, SettingsProvider
from vicecut.application.use_cases.jobs import JobRunner
from vicecut.application.videos import (
    FindVideosJob,
    FoundVideoService,
    VideoFinder,
    VideoSources,
)
from vicecut.bootstrap.factories import StudioAdapters
from vicecut.domain.errors import ConfigError, ViceCutError

log = logging.getLogger(__name__)
CHECK_EVERY_S = 60.0
FIRST_SEARCH_AFTER = timedelta(minutes=1)


class LateJobs:
    """A ``JobSubmitter`` that forwards to the runner once it has been built."""

    def __init__(self) -> None:
        self._runner: JobRunner | None = None

    def bind(self, runner: JobRunner) -> None:
        self._runner = runner

    def submit(self, kind: str, params: Mapping[str, str]) -> str:
        if self._runner is None:
            raise ConfigError("the job runner is not ready yet")
        return self._runner.submit(kind, params).job.id


class SearchTimer:
    """Starts a search job every ``videos.interval_min`` while the search is switched on (the first
    one a minute after start). Read every check, so a settings change applies without a restart."""

    def __init__(self, requests: JobRequests, settings: SettingsProvider, clock: Clock) -> None:
        self._requests = requests
        self._settings = settings
        self._clock = clock
        self._next: datetime | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="video-search", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def tick(self) -> bool:
        """One check; ``True`` when a search was started."""
        videos, now = self._settings.current().videos, self._clock.now()
        if not videos.enabled:
            return False
        if self._next is None:
            self._next = now + FIRST_SEARCH_AFTER
        if now < self._next:
            return False
        self._next = now + timedelta(minutes=videos.interval_min)
        self._requests.search()  # not when one is still running
        return True

    def _run(self) -> None:
        while not self._stop.wait(CHECK_EVERY_S):
            try:
                self.tick()
            except ViceCutError as exc:
                log.warning("video search timer: %s", exc)


@dataclass(frozen=True, slots=True)
class VideoParts:
    service: FoundVideoService
    requests: JobRequests
    job: FindVideosJob
    jobs: LateJobs
    timer: SearchTimer


def build_video_parts(adapters: StudioAdapters, room: Room) -> VideoParts:
    jobs, settings, clock = LateJobs(), adapters.settings_holder, adapters.clock
    store = adapters.found_videos
    requests = JobRequests(JobRequestDeps(jobs, adapters.job_repository, store, clock, room))
    service = FoundVideoService(store, requests, settings, clock)
    sources = VideoSources(adapters.video_search, adapters.channel_repository)
    finder = VideoFinder(sources, store, settings, clock)
    timer = SearchTimer(requests, settings, clock)
    return VideoParts(service, requests, FindVideosJob(finder, service), jobs, timer)
