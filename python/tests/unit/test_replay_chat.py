"""The chat replay download: written without a ".part" file, and a file error is a failed source."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.fakes import make_stream
from vicecut.adapters.youtube import chat
from vicecut.domain.errors import ExternalServiceError


class DownloadError(Exception):
    pass


def fake_yt_dlp(error: Exception, seen: list[dict[str, Any]]) -> Any:
    class YoutubeDL:
        def __init__(self, options: dict[str, Any]) -> None:
            seen.append(options)

        def __enter__(self) -> YoutubeDL:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def download(self, urls: list[str]) -> None:
            raise error

    return SimpleNamespace(YoutubeDL=YoutubeDL, utils=SimpleNamespace(DownloadError=DownloadError))


@pytest.mark.parametrize("error", [OSError(32, "used by another process"), DownloadError("x")])
def test_a_failed_download_is_a_failed_source(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    seen: list[dict[str, Any]] = []
    monkeypatch.setattr(chat, "require", lambda *_: fake_yt_dlp(error, seen))
    with pytest.raises(ExternalServiceError, match="chat replay download failed"):
        list(chat.YtDlpReplayChat().messages(make_stream("vod")))
    assert seen[0]["nopart"] is True


LINE = (
    '{"replayChatItemAction": {"videoOffsetTimeMsec": "1500", "actions": [{"addChatItemAction": '
    '{"item": {"liveChatTextMessageRenderer": {"message": {"runs": [{"text": "vãi"}]}, '
    '"authorName": {"simpleText": "a"}}}}}]}}'
)


def test_a_chat_file_held_for_a_moment_is_read_once_it_is_free(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "v.live_chat.json"
    path.write_text(LINE + "\n", encoding="utf-8")
    real_open, held = Path.open, [2]

    def open_held(self: Path, *args: Any, **kwargs: Any) -> Any:
        if self == path and held[0] > 0:
            held[0] -= 1
            raise PermissionError(32, "used by another process")
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_held)
    waits: list[float] = []
    messages = chat.read_when_free(path, waits.append)
    assert [m.text for m in messages] == ["vãi"] and waits == [0.5, 0.5]


def test_a_chat_file_held_for_good_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def always_held(self: Path, *args: Any, **kwargs: Any) -> Any:
        raise PermissionError(32, "used by another process")

    monkeypatch.setattr(Path, "open", always_held)
    waits: list[float] = []
    with pytest.raises(PermissionError):
        chat.read_when_free(tmp_path / "x.json", waits.append, attempts=3)
    assert len(waits) == 2
