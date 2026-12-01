"""YouTube chat sources.

* Replay (past broadcast): yt-dlp downloads the ``live_chat`` "subtitle" (JSON lines); parsed
  here with ``parse_live_chat_line`` → ``t`` is the video offset in seconds.
* Live: chat-downloader streams messages → ``t`` is the Unix epoch in seconds.
"""

from __future__ import annotations

import json
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

from vicecut.adapters.deps import require
from vicecut.adapters.youtube.progress import YtDlpProgress
from vicecut.application.progress import current_progress
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import ChatMessage, LiveStream

_RENDERERS = {
    "liveChatTextMessageRenderer": False,
    "liveChatPaidMessageRenderer": True,
    "liveChatPaidStickerRenderer": True,
}
_PAID_TYPES = {"paid_message", "paid_sticker"}


def parse_live_chat_line(line: str) -> list[ChatMessage]:
    """Parse one line of yt-dlp's ``<id>.live_chat.json``; ignores non-message actions."""
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return []
    replay = data.get("replayChatItemAction") or {}
    offset_ms = replay.get("videoOffsetTimeMsec", data.get("videoOffsetTimeMsec"))
    if offset_ms is None or int(offset_ms) < 0:
        return []
    t = int(offset_ms) / 1000.0
    return [m for a in replay.get("actions", []) if (m := _action_to_message(a, t)) is not None]


def _action_to_message(action: Mapping[str, Any], t: float) -> ChatMessage | None:
    item = (action.get("addChatItemAction") or {}).get("item") or {}
    for renderer_name, is_paid in _RENDERERS.items():
        renderer = item.get(renderer_name)
        if renderer is not None:
            author = (renderer.get("authorName") or {}).get("simpleText", "")
            return ChatMessage(t, author, _runs_text(renderer.get("message") or {}), is_paid)
    return None


def _runs_text(message: Mapping[str, Any]) -> str:
    parts: list[str] = []
    for run in message.get("runs", []):
        if "text" in run:
            parts.append(run["text"])
        elif "emoji" in run:
            shortcuts = run["emoji"].get("shortcuts") or [""]
            parts.append(shortcuts[0])
    return "".join(parts)


def iter_live_chat_file(path: Path) -> Iterator[ChatMessage]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            yield from parse_live_chat_line(line)


def read_when_free(
    path: Path, sleep: Callable[[float], None], attempts: int = 20, wait_s: float = 0.5
) -> list[ChatMessage]:
    """The messages of a chat file another program may hold for a moment.

    On Windows a virus scanner opens a freshly written file (the chat replay is ~40 MB): opening
    or deleting it then fails with WinError 32 for a few seconds (seen 2026-11-28).
    """
    for attempt in range(attempts):
        try:
            return list(iter_live_chat_file(path))
        except PermissionError:
            if attempt == attempts - 1:
                raise
            sleep(wait_s)
    return []


class YtDlpReplayChat:
    """Downloads the chat replay of a past broadcast with yt-dlp and yields its messages."""

    def __init__(self, sleep: Callable[[float], None] = time.sleep) -> None:
        self._sleep = sleep

    def messages(self, stream: LiveStream) -> Iterable[ChatMessage]:
        yt_dlp = require("yt_dlp", "yt-dlp")
        # A file still held by another program is left behind instead of failing the scan.
        with tempfile.TemporaryDirectory(prefix="vicecut-chat-", ignore_cleanup_errors=True) as tmp:
            options = {
                "skip_download": True,
                "writesubtitles": True,
                "subtitleslangs": ["live_chat"],
                "outtmpl": str(Path(tmp) / "%(id)s.%(ext)s"),
                "quiet": True,
                "noprogress": True,
                # Written straight to its name: renaming the ".part" file failed on Windows with
                # WinError 32 while another program held the fresh file (2026-11-28).
                "nopart": True,
                "progress_hooks": [YtDlpProgress(current_progress(), "the chat replay")],
            }
            try:
                with yt_dlp.YoutubeDL(options) as ydl:
                    ydl.download([stream.url])
            except (yt_dlp.utils.DownloadError, OSError) as exc:
                raise ExternalServiceError(f"chat replay download failed: {exc}") from exc
            chat_file = Path(tmp) / f"{stream.video_id}.live_chat.json"
            if not chat_file.exists():
                raise ExternalServiceError(f"no chat replay available for {stream.video_id}")
            try:
                messages = read_when_free(chat_file, self._sleep)
            except OSError as exc:
                raise ExternalServiceError(f"chat replay unreadable: {exc}") from exc
        yield from messages


class ChatDownloaderLiveChat:
    """Streams live chat via chat-downloader until the stream ends or ``stop`` is set."""

    def __init__(self, inactivity_timeout_s: float = 180.0) -> None:
        self._inactivity_timeout_s = inactivity_timeout_s

    def messages(self, stream: LiveStream, stop: threading.Event) -> Iterable[ChatMessage]:
        chat_downloader = require("chat_downloader", "chat-downloader")
        try:
            chat = chat_downloader.ChatDownloader().get_chat(
                stream.url,
                message_groups=["messages", "superchat"],
                inactivity_timeout=self._inactivity_timeout_s,
            )
            for item in chat:
                if stop.is_set():
                    return
                yield _chat_item_to_message(item)
        except Exception as exc:  # chat-downloader raises many unrelated exception types
            raise ExternalServiceError(f"live chat failed for {stream.video_id}: {exc}") from exc


def _chat_item_to_message(item: Mapping[str, Any]) -> ChatMessage:
    return ChatMessage(
        t=float(item.get("timestamp", 0)) / 1_000_000,
        author=str((item.get("author") or {}).get("name", "")),
        text=str(item.get("message") or ""),
        is_paid=item.get("message_type") in _PAID_TYPES,
    )
