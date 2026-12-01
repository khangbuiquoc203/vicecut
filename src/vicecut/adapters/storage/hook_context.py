"""Keeps what each clip was made from (transcript, timed chat, spike position, paths) as a
JSON file next to its footage, so ``vicecut rehook`` can rewrite the hook later."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from vicecut.application.ports import HookContext, HookRequest
from vicecut.domain.errors import ExternalServiceError, NotFoundError
from vicecut.domain.models import Channel, ChatLine, LiveStream, Transcript, Word
from vicecut.domain.screen import ScreenArea, Webcam

CONTEXT_FILE = "hook_context.json"


class JsonHookContextStore:
    def __init__(self, work_root: Path) -> None:
        self._work_root = work_root

    def save(self, context: HookContext) -> None:
        path = self._path(context.moment_id)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(_encode(context), ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            raise ExternalServiceError(f"cannot save hook context {path}: {exc}") from exc

    def load(self, moment_id: str) -> HookContext:
        path = self._path(moment_id)
        if not path.is_file():
            raise NotFoundError(f"no hook context for clip {moment_id}")
        try:
            return _decode(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ExternalServiceError(f"unreadable hook context {path}: {exc}") from exc

    def _path(self, moment_id: str) -> Path:
        return self._work_root / moment_id / CONTEXT_FILE


def _encode(context: HookContext) -> dict[str, Any]:
    request = context.request
    stream, transcript = request.stream, request.transcript
    return {
        "moment_id": context.moment_id,
        "source": str(context.source),
        "credit": context.credit,
        "output": str(context.output),
        "stream": {
            "video_id": stream.video_id,
            "channel": [stream.channel.channel_id, stream.channel.handle, stream.channel.name],
            "title": stream.title,
            "is_live": stream.is_live,
            "viewers": stream.concurrent_viewers,
        },
        "spike_offset_s": request.spike_offset_s,
        "scene": request.scene,
        "webcam": _webcam(context.webcam),
        "chat": [[c.offset_s, c.author, c.text] for c in request.chat_lines],
        "language": transcript.language,
        "words": [_word(w) for w in transcript.words],
        "lines": [[_word(w) for w in line] for line in transcript.lines],
    }


def _decode(data: dict[str, Any]) -> HookContext:
    stream_data = data["stream"]
    stream = LiveStream(
        str(stream_data["video_id"]),
        Channel(*stream_data["channel"]),
        str(stream_data["title"]),
        bool(stream_data.get("is_live", False)),
        int(stream_data.get("viewers", 0)),
    )
    transcript = Transcript(
        tuple(Word(*w) for w in data["words"]),
        str(data["language"]),
        tuple(tuple(Word(*w) for w in line) for line in data["lines"]),
    )
    chat = tuple(ChatLine(float(t), str(a), str(x)) for t, a, x in data["chat"])
    request = HookRequest(
        stream, transcript, chat, float(data["spike_offset_s"]), str(data.get("scene", ""))
    )
    paths = (Path(data["source"]), str(data["credit"]), Path(data["output"]))
    return HookContext(str(data["moment_id"]), request, *paths, _read_webcam(data.get("webcam")))


def _word(word: Word) -> list[object]:
    return [word.text, word.start, word.end]


def _webcam(webcam: Webcam | None) -> dict[str, list[float]] | None:
    if webcam is None:
        return None
    return {name: [a.x, a.y, a.w, a.h] for name, a in (("box", webcam.box), ("face", webcam.face))}


def _read_webcam(data: Any) -> Webcam | None:
    """Contexts saved before the webcam was kept have none (the clip had no webcam panel then
    either, or the old face search's; a re-render without one is the safe layout)."""
    if not data:
        return None
    return Webcam(ScreenArea(*map(float, data["box"])), ScreenArea(*map(float, data["face"])))
