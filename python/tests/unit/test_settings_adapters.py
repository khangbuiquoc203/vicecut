"""Adapters and factories behind Settings: LLM probe, Telegram test, transcriber, notifier,
pipeline variants, config import, frame preview (fake HTTP; ffmpeg only for the preview)."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from tests.unit.test_bootstrap import example_config
from vicecut.adapters.http import HttpRequest, HttpResponse
from vicecut.adapters.llm.probe import HttpLlmProbe
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.preview import FfmpegFramePreviewer
from vicecut.adapters.media.transcriber import (
    EnsembleTranscriber,
    FasterWhisperTranscriber,
    NullTranscriber,
)
from vicecut.adapters.notify import NullNotifier, TelegramNotifier, TelegramTestMessenger
from vicecut.application.hooks import HeuristicHookWriter
from vicecut.application.publish_router import PublisherRouter
from vicecut.application.rehook import RehookService
from vicecut.application.settings_runtime import SettingsHolder
from vicecut.bootstrap.config import load_config
from vicecut.bootstrap.container import Container
from vicecut.bootstrap.factories.live_parts import SettingsNotifier
from vicecut.bootstrap.settings_import import config_document, settings_from_config
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import ConfigError, ExternalServiceError
from vicecut.domain.settings_changes import SecretName


@dataclass
class FakeHttp:
    responses: dict[str, HttpResponse | Exception] = field(default_factory=dict)
    sent: list[HttpRequest] = field(default_factory=list)

    def send(self, request: HttpRequest) -> HttpResponse:
        self.sent.append(request)
        outcome = self.responses[request.url]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def ok(data: object, status: int = 200) -> HttpResponse:
    return HttpResponse(status, json.dumps(data).encode())


class TestLlmProbe:
    def test_ollama_lists_models_and_the_model_answers(self) -> None:
        http = FakeHttp({
            "http://localhost:11434/api/tags": ok({"models": [{"name": "qwen2.5:7b-instruct"}]}),
            "http://localhost:11434/v1/chat/completions": ok(
                {"choices": [{"message": {"content": "OK"}}]}
            ),
        })  # fmt: skip
        ticks = iter([1.0, 1.25])
        probe = HttpLlmProbe(lambda host: http, monotonic=lambda: next(ticks))
        result = probe.probe("http://localhost:11434/v1", "qwen2.5:7b-instruct", "sk-1", 30)
        assert (result.latency_ms, result.reply) == (250, "OK")
        assert result.installed_models == ("qwen2.5:7b-instruct",)
        assert http.sent[1].headers["Authorization"] == "Bearer sk-1"

    def test_other_servers_and_errors(self) -> None:
        http = FakeHttp({
            "https://api.example.com/api/tags": ExternalServiceError("404"),
            "https://api.example.com/v1/chat/completions": ok({}, status=500),
        })  # fmt: skip
        probe = HttpLlmProbe(lambda host: http)
        with pytest.raises(ExternalServiceError, match="HTTP 500"):
            probe.probe("https://api.example.com/v1", "m", "", 30)
        assert "Authorization" not in http.sent[1].headers


def test_telegram_test_message_raises_without_the_token() -> None:
    url = "https://api.telegram.org/botTOKEN/sendMessage"
    TelegramTestMessenger(FakeHttp({url: ok({"ok": True})})).send("TOKEN", "-100", "hi")
    with pytest.raises(ExternalServiceError) as caught:
        TelegramTestMessenger(FakeHttp({url: ok({}, status=400)})).send("TOKEN", "-100", "hi")
    assert "TOKEN" not in str(caught.value)


@pytest.fixture
def container(tmp_path: Path) -> Container:
    c = Container(load_config(example_config(tmp_path)))
    holder = SettingsHolder()
    holder.replace(AppSettings())
    c.settings_provider = holder
    return c


def set_settings(container: Container, settings: AppSettings) -> None:
    holder = container.settings_provider
    assert isinstance(holder, SettingsHolder)
    holder.replace(settings)


def test_transcriber_variants_follow_the_settings(container: Container, tmp_path: Path) -> None:
    transcriber = container.pipeline.transcriber
    ai = AppSettings().ai
    off = transcriber._build(replace(ai, transcribe_enabled=False))
    assert isinstance(off.full, NullTranscriber) and isinstance(off.quick, NullTranscriber)
    for isolation in ("off", "primary", "alternative"):
        built = transcriber._build(
            replace(ai, secondary_models=("tiny",), vocal_isolation=isolation)
        )
        assert isinstance(built.full, EnsembleTranscriber)
        assert isinstance(built.quick, FasterWhisperTranscriber)  # one pass, the primary model
    set_settings(container, replace(AppSettings(), ai=replace(ai, transcribe_enabled=False)))
    assert container.pipeline.transcribe(tmp_path / "x.wav").words == ()
    assert transcriber.quick().transcribe(tmp_path / "x.wav").words == ()


def test_pipeline_parts_without_an_llm(container: Container) -> None:
    ai = replace(AppSettings().ai, judge_provider="heuristic", subtitle_ai_review=False)
    set_settings(container, replace(AppSettings(), ai=ai))
    assert isinstance(container.hook_writer, HeuristicHookWriter)
    assert isinstance(container.rehook_service, RehookService)
    with_llm = replace(AppSettings().ai, subtitle_ai_review=False, hook_model="gemma3:12b")
    set_settings(container, replace(AppSettings(), version=2, ai=with_llm))
    assert not isinstance(container.hook_writer, HeuristicHookWriter)


def test_notifier_follows_settings_and_secret(container: Container) -> None:
    notifier = container.notifier
    assert isinstance(notifier, SettingsNotifier)
    assert isinstance(notifier._bound.get(), NullNotifier)
    container.secrets.put(SecretName.TELEGRAM_BOT_TOKEN, "123:abc")
    on = replace(AppSettings().notifications, telegram_enabled=True, telegram_chat_id="-100")
    set_settings(container, replace(AppSettings(), notifications=on))
    assert isinstance(notifier._bound.get(), TelegramNotifier)


def test_official_mode_needs_credentials(container: Container) -> None:
    with pytest.raises(ConfigError):
        _ = container.tiktok_app
    router = PublisherRouter(lambda: "nope", {})
    with pytest.raises(ConfigError):
        router.publish("a", Path("x.mp4"), "c")


def test_config_values_out_of_range_fall_back_to_defaults(tmp_path: Path) -> None:
    config = load_config(example_config(tmp_path))
    config.live.poll_interval_s = 5  # below Studio's minimum (30 s)
    settings = settings_from_config(config)
    assert settings.live.poll_interval_s == AppSettings().live.poll_interval_s
    assert config_document(config)["ai"]["llm_model"] == config.judge.model


@pytest.mark.ffmpeg
@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")
def test_preview_copies_bundled_fonts(tmp_path: Path) -> None:
    fonts = tmp_path / "fonts"
    fonts.mkdir()
    (fonts / "Fake.ttf").write_bytes(b"not a real font")  # libass falls back to a system font
    previewer = FfmpegFramePreviewer(FfmpegRunner(timeout_s=30), tmp_path / "work", fonts)
    assert previewer.preview(AppSettings(), None).startswith(b"\x89PNG")
    assert (tmp_path / "work" / "fonts" / "Fake.ttf").exists()
