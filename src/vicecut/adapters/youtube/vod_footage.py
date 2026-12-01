"""Past broadcasts: only the needed section of a video is downloaded, at the height asked for.

The video's formats are extracted once and reused for every section of the scan: extracting costs
a few requests and a JavaScript challenge each time, which added up when a scan downloaded several
sections. Downloading several sections at the same time is safe: each uses its own yt-dlp session.
"""

from __future__ import annotations

import copy
import logging
import threading
import time
import uuid
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from vicecut.adapters.deps import require
from vicecut.adapters.media.encoders import EncoderChain
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.progress_tail import ProgressFileTail
from vicecut.adapters.youtube.challenge import ChallengeWatch
from vicecut.adapters.youtube.dash_sections import (
    CutJob,
    DashSections,
    NoDashIndexError,
    byte_chunks,
    cut_sections,
)
from vicecut.adapters.youtube.progress import YtDlpProgress
from vicecut.application.progress import current_progress
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import LiveStream, TimeWindow

log = logging.getLogger(__name__)
MAX_HEIGHT = 1080
RANGE_WORKERS = 4
INFO_TTL_S = 3 * 3600  # formats expire after about six hours


def vod_format(height: int) -> str:
    cap = min(height, MAX_HEIGHT)
    return f"bv*[height<={cap}]+ba/b[height<={cap}]/b"


class _InfoCache:
    """Raw yt-dlp info per video, kept for a while; one extraction at a time."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._items: dict[str, tuple[float, Mapping[str, Any]]] = {}

    def get(self, key: str, load: Callable[[], Mapping[str, Any]]) -> Mapping[str, Any]:
        with self._lock:
            hit = self._items.get(key)
            if hit is not None and self._clock() - hit[0] < INFO_TTL_S:
                return hit[1]
            info = load()
            self._items[key] = (self._clock(), info)
            return info

    def drop(self, key: str) -> None:
        with self._lock:
            self._items.pop(key, None)


class YtDlpVodFootage:
    """Downloads only the needed section of a past broadcast (retrying transient failures)."""

    def __init__(
        self,
        attempts: int = 3,
        extra: Callable[[], Mapping[str, Any]] = dict,
        local_cut: tuple[FfmpegRunner, EncoderChain] | None = None,
    ) -> None:
        self._attempts = attempts
        self._extra = extra  # e.g. the user's cookies
        self._cache = _InfoCache()
        self._local_cut = local_cut  # with it: HLS segments + a local cut (fast); else ffmpeg reads

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path:
        return self.fetch_at(stream, window, workdir, MAX_HEIGHT)

    def fetch_at(
        self,
        stream: LiveStream,
        window: TimeWindow,
        workdir: Path,
        height: int,
        name: str = "source",
    ) -> Path:
        yt_dlp = require("yt_dlp", "yt-dlp")
        for attempt in range(1, self._attempts + 1):
            try:
                return self._download(yt_dlp, stream, window, workdir, (height, name))
            except yt_dlp.utils.DownloadError as exc:
                # ffmpeg sometimes crashes mid-section on a network hiccup (or the links expired):
                # start clean, extract again, retry.
                self._cache.drop(stream.video_id)
                for partial in workdir.glob(f"{name}.*"):
                    partial.unlink(missing_ok=True)
                if attempt == self._attempts:
                    raise ExternalServiceError(f"VOD download failed: {exc}") from exc
                log.warning("VOD download attempt %d failed, retrying: %s", attempt, exc)
        raise ExternalServiceError("VOD download failed")  # unreachable: loop returns/raises

    def _download(
        self,
        yt_dlp: Any,
        stream: LiveStream,
        window: TimeWindow,
        workdir: Path,
        quality: tuple[int, str],
    ) -> Path:
        name = quality[1]
        info = self._cache.get(stream.video_id, lambda: self._extract(yt_dlp, stream))
        if self._local_cut is not None:
            try:
                return self._from_fragments(yt_dlp, info, window, workdir, quality)
            except NoDashIndexError as exc:
                log.info("%s: %s; ffmpeg reads the section", stream.video_id, exc)
        progress_file = workdir / f"{name}.progress"
        tail = ProgressFileTail(progress_file, window.duration, current_progress(), "the video")
        options = self._options(window, workdir, quality, progress_file)
        with tail, yt_dlp.YoutubeDL(options) as ydl:
            ydl.process_ie_result(copy.deepcopy(dict(info)), download=True)
        return _output(workdir, f"{name}.")

    def _from_fragments(
        self,
        yt_dlp: Any,
        info: Mapping[str, Any],
        window: TimeWindow,
        workdir: Path,
        quality: tuple[int, str],
    ) -> Path:
        assert self._local_cut is not None  # noqa: S101 - checked by the caller
        (height, name), (runner, encoders) = quality, self._local_cut
        options = {
            **self._extra(),
            "quiet": True,
            "noprogress": True,
            "format": dash_format(height),
        }
        with yt_dlp.YoutubeDL(options) as ydl:
            video_format, audio_format = _chosen(yt_dlp, ydl, info)
            sections = DashSections()
            video = sections.download(
                _ranged(yt_dlp, ydl, video_format, workdir), window, workdir / f"{name}.video.mp4"
            )
            audio = sections.download(
                _ranged(yt_dlp, ydl, audio_format, workdir), window, workdir / f"{name}.audio.m4a"
            )
        output = workdir / f"{name}.mp4"
        try:
            cut_sections(runner, encoders, CutJob(video, audio, window.duration, output))
        finally:
            video.path.unlink(missing_ok=True)
            audio.path.unlink(missing_ok=True)
        return output

    def _extract(self, yt_dlp: Any, stream: LiveStream) -> Mapping[str, Any]:
        watch = ChallengeWatch()
        options = {**self._extra(), "quiet": True, "skip_download": True, "logger": watch}
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(stream.url, download=False, process=False) or {}
        watch.report()
        return info

    def _options(
        self, window: TimeWindow, workdir: Path, quality: tuple[int, str], progress_file: Path
    ) -> dict[str, Any]:
        height, name = quality
        download_range_func = require("yt_dlp.utils", "yt-dlp").download_range_func
        return {
            **self._extra(),
            "format": vod_format(height),
            "outtmpl": str(workdir / f"{name}.%(ext)s"),
            "download_ranges": download_range_func(None, [(window.start, window.end)]),
            "force_keyframes_at_cuts": True,
            "merge_output_format": "mp4",
            "quiet": True,
            "noprogress": True,
            "progress_hooks": [YtDlpProgress(current_progress(), "the video section")],
            # yt-dlp is silent while ffmpeg cuts the section, so ffmpeg reports to a file we follow
            "external_downloader_args": {"ffmpeg_o": ["-progress", str(progress_file), "-nostats"]},
        }


def dash_format(height: int) -> str:
    """Fragmented MP4 video (H.264 first: every decoder has it) and the original M4A audio."""
    cap = min(height, MAX_HEIGHT)
    video = f"bv*[ext=mp4][vcodec^=avc1][height<={cap}]/bv*[ext=mp4][height<={cap}]"
    return f"({video})+(ba[ext=m4a][format_note*=original]/ba[ext=m4a])"


def _chosen(yt_dlp: Any, ydl: Any, info: Mapping[str, Any]) -> tuple[Mapping[str, Any], ...]:
    try:
        chosen = ydl.process_ie_result(copy.deepcopy(dict(info)), download=False)
    except yt_dlp.utils.DownloadError as exc:
        raise NoDashIndexError(f"no fragmented MP4 formats ({exc})") from exc
    formats = tuple(chosen.get("requested_formats") or ())
    if len(formats) != 2:
        raise NoDashIndexError("no separate video and audio formats")
    return formats


def _ranged(
    yt_dlp: Any, ydl: Any, fmt: Mapping[str, Any], workdir: Path
) -> Callable[[int, int], bytes]:
    """Bytes ``[start, end]`` of a format, through yt-dlp's own downloader (its requests are the
    ones YouTube serves at full speed; it reads a ``Range`` header given with the format)."""

    def fetch(start: int, end: int) -> bytes:
        """Several pieces at once: YouTube slows down one long request (measured)."""
        with ThreadPoolExecutor(max_workers=RANGE_WORKERS) as pool:
            return b"".join(pool.map(lambda piece: one(*piece), byte_chunks(start, end)))

    def one(start: int, end: int) -> bytes:
        part = workdir / f".{fmt.get('format_id')}-{start}-{uuid.uuid4().hex[:8]}.range"
        ranged = copy.deepcopy(dict(fmt))
        ranged["http_headers"] = {
            **(fmt.get("http_headers") or {}),
            "Range": f"bytes={start}-{end}",
        }
        ranged.pop("downloader_options", None)  # its chunking breaks a given Range
        if not ydl.dl(str(part), ranged) or not part.exists():
            raise yt_dlp.utils.DownloadError(f"bytes {start}-{end} of {fmt.get('format_id')}")
        try:
            return part.read_bytes()
        finally:
            part.unlink(missing_ok=True)

    return fetch


def _output(directory: Path, prefix: str) -> Path:
    matches = sorted(p for p in directory.iterdir() if p.name.startswith(prefix))
    if not matches:
        raise ExternalServiceError(f"expected output {prefix}* in {directory}")
    return matches[0]
