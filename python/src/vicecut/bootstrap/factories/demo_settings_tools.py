"""The Settings screen's test buttons in the demo: nothing leaves the machine."""

from __future__ import annotations

from vicecut.application.ports import FramePreviewer, LlmProbeResult
from vicecut.application.settings_runtime import SettingsHolder
from vicecut.application.use_cases.secrets import SecretService
from vicecut.application.use_cases.settings_tools import SettingsTools, SettingsToolsDeps


class DemoProbe:
    def probe(self, base_url: str, model: str, api_key: str, timeout_s: float) -> LlmProbeResult:
        return LlmProbeResult(420, "OK", ("qwen2.5:7b-instruct", "gemma3:12b"))


class DemoMessenger:
    def send(self, bot_token: str, chat_id: str, text: str) -> None:
        """Demo: nothing is sent."""


def demo_settings_tools(
    holder: SettingsHolder, secrets: SecretService, previewer: FramePreviewer
) -> SettingsTools:
    deps = SettingsToolsDeps(holder, secrets, DemoProbe(), DemoMessenger(), previewer, lambda: None)
    return SettingsTools(deps)
