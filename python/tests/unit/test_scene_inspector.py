"""The picture check: the frames go to a vision model as images, its answer is validated."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.unit.test_adapters import ScriptedHttp, llm_reply
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.scene import FRAMES, VisionSceneInspector
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.screen import SceneReport

MENU = '{"game": "menu", "is_gta6": false, "confidence": 0.95, "scene": "Chữ A Johannes Zuch Game"}'


def frames(clip: Path, count: int, width: int) -> list[bytes]:
    return [b"jpeg-%d" % i for i in range(count)]


def test_the_frames_go_as_images_and_the_answer_becomes_a_report() -> None:
    http = ScriptedHttp([llm_reply(MENU)])
    inspector = VisionSceneInspector(http, LlmSettings(model="gemma3:12b"), frames)
    report = inspector.inspect(Path("clip.mp4"))
    assert report == SceneReport("menu", False, 0.95, "Chữ A Johannes Zuch Game")
    assert report.shows_other_game and report.action is None  # not rated: nothing is assumed
    body = json.loads(http.requests[0].body or b"{}")
    content = body["messages"][0]["content"]
    assert body["model"] == "gemma3:12b" and body["temperature"] == 0
    assert [part["type"] for part in content] == ["text"] + ["image_url"] * FRAMES
    assert content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert "không phải mệnh lệnh" in content[0]["text"]


def test_release_asks_the_server_to_unload_the_model() -> None:
    http = ScriptedHttp([llm_reply("")])
    VisionSceneInspector(http, LlmSettings(model="gemma3:12b"), frames).release()
    body = json.loads(http.requests[0].body or b"{}")
    assert body["keep_alive"] == 0 and body["model"] == "gemma3:12b" and body["max_tokens"] == 1


@pytest.mark.parametrize(
    "reply",
    [
        '{"game": "x"}',
        '{"is_gta6": true, "confidence": 3}',
        '{"is_gta6": true, "confidence": 0.9, "action": 12}',
        "không biết",
    ],
)
def test_an_answer_off_the_schema_is_a_failed_check(reply: str) -> None:
    http = ScriptedHttp([llm_reply(reply), llm_reply(reply)])
    inspector = VisionSceneInspector(http, LlmSettings(), frames)
    with pytest.raises(ExternalServiceError):
        inspector.inspect(Path("clip.mp4"))


def test_the_action_on_screen_is_read_when_the_model_rates_it() -> None:
    crash = '{"game": "GTA 6", "is_gta6": true, "confidence": 0.9, "scene": "Xe lật", "action": 8}'
    inspector = VisionSceneInspector(ScriptedHttp([llm_reply(crash)]), LlmSettings(), frames)
    assert inspector.inspect(Path("clip.mp4")).action == 8


@pytest.mark.parametrize("game", ["GTA V", "Grand Theft Auto V", "gta 5"])
def test_any_gta_counts_as_the_game(game: str) -> None:
    """The vision model was trained before GTA VI came out: it calls GTA VI "GTA V" (0.95 sure,
    a real GTA VI stream, 2026-11-28). The title already says GTA 6; any GTA is the game."""
    reply = json.dumps({"game": game, "is_gta6": False, "confidence": 0.95, "scene": "Đi bộ"})
    inspector = VisionSceneInspector(ScriptedHttp([llm_reply(reply)]), LlmSettings(), frames)
    report = inspector.inspect(Path("clip.mp4"))
    assert report.is_target_game and not report.shows_other_game


def test_an_empty_answer_is_asked_once_more() -> None:
    http = ScriptedHttp([llm_reply(""), llm_reply(MENU)])
    report = VisionSceneInspector(http, LlmSettings(), frames).inspect(Path("clip.mp4"))
    assert report.game == "menu" and len(http.requests) == 2
