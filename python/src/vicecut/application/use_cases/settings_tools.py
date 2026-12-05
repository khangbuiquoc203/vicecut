"""Use case: the Settings page's check and preview buttons, run on the values being edited.

Every tool takes the unsaved draft (``{section: {field: value}}``) on top of the saved settings,
validates it like a save would, and never stores anything.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vicecut.application.ports import (
    FramePreviewer,
    LlmProbe,
    LlmProbeResult,
    SettingsProvider,
    TestMessenger,
)
from vicecut.application.use_cases.secrets import SecretService
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import DomainError
from vicecut.domain.models import Channel, LiveStream, Verdict
from vicecut.domain.post_text import CaptionConfig, build_caption
from vicecut.domain.settings_changes import SecretName
from vicecut.domain.settings_codec import Patch, merge_patch, parse_document, to_document

# Invented sample (Vietnamese, like real clips) for the caption preview.
SAMPLE_VERDICT = Verdict(
    8,
    "Pha cứu thua không tưởng 😱",
    "Không ai ngờ pha này lại lật ngược cả trận…",
    ("#gta6", "#gtavi"),
    "funny",
    "Chat bùng nổ ngay sau pha cứu thua",
)
SAMPLE_STREAM = LiveStream(
    "demo", Channel("UCdemo", "@meoluoi", "Mèo Lười Gaming"), "Live tối nay", False
)
TEST_MESSAGE = "✅ ViceCut: test message. Notifications are working."


@dataclass(frozen=True, slots=True)
class SettingsToolsDeps:
    provider: SettingsProvider
    secrets: SecretService
    probe: LlmProbe
    messenger: TestMessenger
    previewer: FramePreviewer
    latest_clip: Callable[[], Path | None]  # a recent video for the preview background


@dataclass(frozen=True, slots=True)
class AiCheck:
    result: LlmProbeResult
    model: str

    @property
    def model_installed(self) -> bool | None:
        """None when the server does not list its models (not Ollama)."""
        installed = self.result.installed_models
        return self.model in installed if installed else None


class SettingsTools:
    def __init__(self, deps: SettingsToolsDeps) -> None:
        self._deps = deps

    def check_ai(self, draft: Patch) -> AiCheck:
        ai = self._draft(draft).ai
        api_key = self._deps.secrets.value(SecretName.LLM_API_KEY)
        result = self._deps.probe.probe(ai.llm_base_url, ai.llm_model, api_key, ai.llm_timeout_s)
        return AiCheck(result, ai.llm_model)

    def send_test_message(self, draft: Patch) -> None:
        chat_id = self._draft(draft).notifications.telegram_chat_id.strip()
        token = self._deps.secrets.value(SecretName.TELEGRAM_BOT_TOKEN)
        if not chat_id or not token:
            raise DomainError("set the Telegram chat id and bot token first")
        self._deps.messenger.send(token, chat_id, TEST_MESSAGE)

    def preview_caption(self, draft: Patch) -> str:
        publishing = self._draft(draft).publishing
        config = CaptionConfig(publishing.caption_template, publishing.base_hashtags)
        return build_caption(SAMPLE_VERDICT, SAMPLE_STREAM, config)

    def preview_frame(self, draft: Patch) -> bytes:
        return self._deps.previewer.preview(self._draft(draft), self._deps.latest_clip())

    def _draft(self, draft: Patch) -> AppSettings:
        current = self._deps.provider.current()
        return parse_document(merge_patch(to_document(current), draft), current.version)
