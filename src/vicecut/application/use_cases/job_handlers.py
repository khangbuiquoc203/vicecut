"""Job handlers: thin commands delegating to existing use cases."""

from __future__ import annotations

import threading

from vicecut.application.ports import Clock, JobParams, Rehooker
from vicecut.application.ports.videos import FoundVideoStore, ScanLog
from vicecut.application.progress import (
    AUDIO,
    CHAT_REPLAY,
    COMMENTS,
    DETECTING,
    DOWNLOADING,
    HOOK,
    METADATA,
    RATING,
    RENDERING,
    SELECTING,
    SPEECH,
    TRANSCRIBING,
    TRIMMING,
    current_progress,
)
from vicecut.application.use_cases.jobs import CancelToken, ProgressReporter
from vicecut.application.vod import VodScanner, VodScanResult
from vicecut.domain.clip_budget import MAX_CLIPS_PER_VIDEO
from vicecut.domain.errors import DomainError, LoginRequiredError, NotFoundError
from vicecut.domain.progress import StagePlan
from vicecut.domain.scanned_videos import ScannedVideo, youtube_video_id

SCAN_VOD = "scan_vod"
REHOOK_CLIP = "rehook_clip"
# How much of a typical scan each stage is.
SCAN_VOD_STAGES = (
    StagePlan(METADATA, 1),
    StagePlan(COMMENTS, 1),
    StagePlan(AUDIO, 2),
    StagePlan(SPEECH, 4),
    StagePlan(CHAT_REPLAY, 3),
    StagePlan(DETECTING, 2),
    StagePlan(SELECTING, 1),
    StagePlan(DOWNLOADING, 5),
    StagePlan(TRANSCRIBING, 5),
    StagePlan(TRIMMING, 2),
    StagePlan(RATING, 2),
    StagePlan(RENDERING, 6),
)
REHOOK_STAGES = (StagePlan(HOOK, 2), StagePlan(RENDERING, 6))


class ScanVodJob:
    """Find the best moments of a past broadcast and render them (not published). Each
    video is scanned once (ADR 0011): a finished scan is recorded, a video recorded is skipped."""

    kind = SCAN_VOD
    stages: tuple[StagePlan, ...] = SCAN_VOD_STAGES

    def __init__(
        self, scanner: VodScanner, scans: ScanLog, found: FoundVideoStore, clock: Clock
    ) -> None:
        self._scanner = scanner
        self._scans = scans
        self._found = found
        self._clock = clock
        # One scan at a time: two scans load Whisper and the language models side by side, and
        # they do not fit in the GPU together (the job runner runs two jobs at once).
        self._gpu = threading.Lock()

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        url = params.get("url", "").strip()
        if not url.startswith(
            ("https://www.youtube.com/", "https://youtube.com/", "https://youtu.be/")
        ):
            raise DomainError("a YouTube link is required (https://www.youtube.com/...)")
        video_id, max_clips = youtube_video_id(url), _max_clips(params.get("max_clips", ""))
        if self._gpu.locked():
            current_progress().note("Waiting for the scan before this one to finish")
        with self._gpu:
            return self._scan_once(url, video_id, max_clips, cancel)

    def _scan_once(
        self, url: str, video_id: str, max_clips: int | None, cancel: CancelToken
    ) -> str:
        """Checked once its turn has come: a duplicate that waited is skipped."""
        done = self._scans.find(video_id)
        if done is not None:
            return f"Already scanned on {done.scanned_at:%Y-%m-%d} ({done.clips} clips): skipped"
        cancel.raise_if_cancelled()
        try:
            result = self._scanner.scan(url, max_clips)
        except LoginRequiredError:
            self._set_aside(video_id)
            raise
        return self._recorded(result)

    def _set_aside(self, video_id: str) -> None:
        """A sign-in wall does not go away by itself: the video is not scanned again on its own
        (the autopilot and the retry of unfinished scans skip it)."""
        try:
            video = self._found.get(video_id)
        except NotFoundError:  # scanned by link, not a video Discover found
            return
        self._found.save(video.needs_sign_in())

    def _recorded(self, result: VodScanResult) -> str:
        made = len(result.produced)
        self._scans.record(ScannedVideo(result.video_id, result.title, made, self._clock.now()))
        return f"{made} clips from {result.candidates} moments"


class RehookClipJob:
    """Write a new hook for an unpublished clip and re-render it."""

    kind = REHOOK_CLIP
    stages: tuple[StagePlan, ...] = REHOOK_STAGES

    def __init__(self, rehook: Rehooker) -> None:
        self._rehook = rehook

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        clip_id = params.get("clip_id", "").strip()
        if not clip_id:
            raise DomainError("clip_id is required")
        cancel.raise_if_cancelled()
        decision = self._rehook.rehook(clip_id)
        return decision.chosen.text


def _max_clips(raw: str) -> int | None:
    """``None`` (no number): the scan aims for ``videos.clips_per_hour`` of the video's length."""
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        raise DomainError(f"max_clips must be a number, got {raw!r}") from None
    if not 1 <= value <= MAX_CLIPS_PER_VIDEO:
        raise DomainError(f"max_clips must be between 1 and {MAX_CLIPS_PER_VIDEO}")
    return value
