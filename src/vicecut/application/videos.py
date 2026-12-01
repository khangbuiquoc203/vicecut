"""Finding GTA VI videos and turning them into scans (ADR 0008).

``VideoFinder`` searches every configured query, keeps what ``VideoFilter`` accepts and stores it.
``FoundVideoService`` is what the Discover page does with a found video (scan it, dismiss it) and
what the autopilot does on its own when the user switched it on. ``FindVideosJob`` runs a search as
a job.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from vicecut.application.job_requests import (
    FIND_VIDEOS,
    JobRequests,
    JobStarted,
    ScanRequest,
)
from vicecut.application.ports import Clock, JobParams, SettingsProvider
from vicecut.application.ports.studio import WatchlistSource
from vicecut.application.ports.videos import FoundVideoStore, VideoSearch
from vicecut.application.progress import CHECKING, SEARCHING, ProgressSink, current_progress
from vicecut.application.use_cases.jobs import CancelToken, ProgressReporter
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.found_videos import (
    FoundStatus,
    FoundVideo,
    VideoFilter,
    VideoHit,
    autopilot_picks,
    followed_picks,
    scanned_since,
)
from vicecut.domain.progress import StagePlan
from vicecut.domain.storage_policy import StorageFullError

log = logging.getLogger(__name__)
FIND_VIDEOS_STAGES = (StagePlan(SEARCHING, 3), StagePlan(CHECKING, 7))
FOLLOWED_LIMIT = 10  # newest videos looked at per tab of a followed channel
# A followed video's scan that has not finished by then failed or was cut short: start it again (a
# scan waits for the one before it, and a long video takes about an hour).
RETRY_AFTER = timedelta(hours=6)


@dataclass(frozen=True, slots=True)
class VideoSources:
    """Where videos are found: the YouTube search and the streamers the user follows."""

    search: VideoSearch
    followed: WatchlistSource


@dataclass(frozen=True, slots=True)
class FindResult:
    looked_at: int
    new: int


class VideoFinder:
    def __init__(
        self,
        sources: VideoSources,
        store: FoundVideoStore,
        settings: SettingsProvider,
        clock: Clock,
    ) -> None:
        self._search = sources.search
        self._followed = sources.followed
        self._store = store
        self._settings = settings
        self._clock = clock

    def find(self) -> FindResult:
        videos = self._settings.current().videos
        rule, progress = videos.video_filter(), current_progress()
        hits = self._hits(videos.queries, videos.max_results_per_query, progress)
        if videos.scan_followed:
            hits = self._followed_hits(progress) + hits
        unique = list({h.video_id: h for h in reversed(hits)}.values())[::-1]
        fresh = [h for h in unique if rule.worth_a_look(h) and not self._store.known(h.video_id)]
        progress.note(f"{len(hits)} video(s) found, {len(fresh)} worth a closer look")
        progress.enter(CHECKING, "Checking the videos")
        progress.set_total((CHECKING,), len(fresh))
        new = sum(1 for hit in fresh if self._check(hit, rule, progress))
        progress.complete(CHECKING)
        progress.note(f"{new} new GTA VI video(s)")
        return FindResult(len(hits), new)

    def _hits(self, queries: Sequence[str], limit: int, progress: ProgressSink) -> list[VideoHit]:
        progress.enter(SEARCHING, "Searching YouTube")
        seen: dict[str, VideoHit] = {}
        for index, query in enumerate(queries, start=1):
            try:
                for hit in self._search.search(query, limit):
                    seen.setdefault(hit.video_id, hit)
            except ExternalServiceError as exc:
                progress.note(f"Search “{query}” failed: {str(exc)[:120]}")
            progress.update(index / len(queries), f"Searched “{query}”")
        progress.complete(SEARCHING)
        return list(seen.values())

    def _followed_hits(self, progress: ProgressSink) -> list[VideoHit]:
        """The newest finished streams and uploads of every followed streamer."""
        hits: list[VideoHit] = []
        for channel in self._followed.followed():
            try:
                found = self._search.channel_videos(channel, FOLLOWED_LIMIT)
            except ExternalServiceError as exc:
                progress.note(f"Videos of {channel.handle} failed: {str(exc)[:120]}")
                continue
            hits += [replace(hit, channel=channel, from_followed=True) for hit in found]
        return hits

    def _check(self, hit: VideoHit, rule: VideoFilter, progress: ProgressSink) -> bool:
        try:
            details = self._search.details(hit.video_id)
        except ExternalServiceError as exc:
            log.info("could not check %s: %s", hit.video_id, exc)
            progress.item_done(CHECKING)
            return False
        now = self._clock.now()
        video = FoundVideo(
            hit.video_id, details.title or hit.title, hit.channel, details.duration_s,
            details.views, details.published_at, details.was_live, now,
            from_followed=hit.from_followed,
        )  # fmt: skip
        accepted = not details.live_now and rule.accepts(video, now)
        if accepted:
            self._store.save(video)
            progress.note(f"New: {video.title[:90]} ({video.channel.name})")
        progress.item_done(CHECKING)
        return accepted


class FoundVideoService:
    def __init__(
        self,
        store: FoundVideoStore,
        requests: JobRequests,
        settings: SettingsProvider,
        clock: Clock,
    ) -> None:
        self._store = store
        self._requests = requests
        self._settings = settings
        self._clock = clock

    def new_videos(self) -> Sequence[FoundVideo]:
        return self._store.list(FoundStatus.NEW)

    def scan(self, video_id: str, max_clips: int | None = None) -> JobStarted:
        """Starts the usual scan job (or returns the one already scanning it); the video is not
        suggested again. Without ``max_clips`` the scan aims for ``videos.clips_per_hour`` of
        the video's length."""
        video = self._store.get(video_id)
        return self._requests.scan(ScanRequest(video.url, max_clips, video.title, video.video_id))

    def dismiss(self, video_id: str) -> None:
        self._store.save(self._store.get(video_id).dismissed())

    def set_aside(self, status: FoundStatus) -> Sequence[FoundVideo]:
        """Dismissed by the user, or behind a YouTube sign-in: listed so they can be restored."""
        return self._store.list(status)

    def restore(self, video_id: str) -> None:
        self._store.save(self._store.get(video_id).restored())

    def autopilot(self) -> list[str]:
        """Within the daily budget: the followed streamers' new videos first (``scan_followed``),
        then, when the user switched it on, the most watched of the other new videos."""
        videos, now = self._settings.current().videos, self._clock.now()
        done = scanned_since(self._store.list(FoundStatus.SCANNED), _start_of_day(now))
        budget = max(videos.auto_scan_per_day - done, 0)
        new, retry = self.new_videos(), self._store.unfinished(now - RETRY_AFTER)
        picks = followed_picks([*new, *retry]) if videos.scan_followed else []
        if videos.auto_scan:
            picks += autopilot_picks([v for v in new if not v.from_followed], now, budget)
        return self._scan_all(picks[:budget])

    def _scan_all(self, picks: Sequence[FoundVideo]) -> list[str]:
        """Stops at the first scan the storage limit holds back (the rest would wait too)."""
        started: list[str] = []
        for video in picks:
            try:
                started.append(self.scan(video.video_id).job_id)
            except StorageFullError as exc:
                log.warning("autopilot paused: %s", exc)
                break
        return started


class FindVideosJob:
    kind = FIND_VIDEOS
    stages: tuple[StagePlan, ...] = FIND_VIDEOS_STAGES

    def __init__(self, finder: VideoFinder, service: FoundVideoService) -> None:
        self._finder = finder
        self._service = service

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        cancel.raise_if_cancelled()
        result = self._finder.find()
        started = self._service.autopilot()
        if started:
            current_progress().note(f"Autopilot started {len(started)} scan(s)")
        return f"{result.new} new videos ({len(started)} scans started)"


def _start_of_day(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)
