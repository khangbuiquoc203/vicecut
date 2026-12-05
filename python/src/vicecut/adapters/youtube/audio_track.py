"""A video's audio track only (about 0.45 MB per minute), never the picture: what the loudness
measure and the speech reading of a whole video need."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vicecut.adapters.deps import require
from vicecut.adapters.youtube.login import translated
from vicecut.adapters.youtube.progress import YtDlpProgress
from vicecut.application.progress import current_progress
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.video import VideoMetadata

AUDIO_FORMAT = "bestaudio[abr<=64]/worstaudio/bestaudio"


def download_audio(video: VideoMetadata, workdir: Path, extra: Mapping[str, Any]) -> Path:
    """Into ``workdir`` (the caller removes it). ``extra``: the user's yt-dlp options (cookies)."""
    yt_dlp = require("yt_dlp", "yt-dlp")
    options = {
        **extra,
        "format": AUDIO_FORMAT,
        "outtmpl": str(workdir / "audio.%(ext)s"),
        "quiet": True,
        "noprogress": True,
        "progress_hooks": [YtDlpProgress(current_progress(), "the audio track")],
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([video.stream.url])
    except yt_dlp.utils.DownloadError as exc:
        raise translated(ExternalServiceError(f"audio download failed: {exc}")) from exc
    files = sorted(p for p in workdir.iterdir() if p.name.startswith("audio."))
    if not files:
        raise ExternalServiceError("the audio download left no file")
    return files[0]
