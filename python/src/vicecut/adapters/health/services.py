"""Health checks about the services ViceCut depends on: Ollama, Whisper, YouTube, Chromium."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlparse

from vicecut.adapters.http import HttpClient, HttpRequest
from vicecut.adapters.youtube.ytdlp import Extractor
from vicecut.application.ports import SettingsProvider
from vicecut.application.ports.health import PlatformDetector
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.health import CheckResult, FixHints, Severity
from vicecut.domain.settings_sections import JudgeProvider

PROBE_VIDEO = "https://www.youtube.com/watch?v=jNQXAC9IVRw"  # the first video ever uploaded
BOT_CHECK_MARKERS = ("sign in to confirm", "not a bot")


class _Base:
    check_id = ""
    title = ""
    severity = Severity.WARNING

    def __init__(self, platform: PlatformDetector) -> None:
        self._platform = platform

    def _result(
        self,
        passed: bool,
        detail: str,
        hints: FixHints | None = None,
        severity: Severity | None = None,
    ) -> CheckResult:
        hint = "" if passed or hints is None else hints.for_platform(self._platform.platform())
        return CheckResult(
            self.check_id, self.title, severity or self.severity, passed, detail, hint
        )


class OllamaModels:
    """The models an Ollama server has pulled (``/api/tags``); raises when it is not reachable."""

    def __init__(self, http_for: Callable[[str], HttpClient]) -> None:
        self._http_for = http_for

    def installed(self, base_url: str) -> tuple[str, ...]:
        parsed = urlparse(base_url)
        http = self._http_for(parsed.hostname or "localhost")
        data = http.send(
            HttpRequest("GET", f"{parsed.scheme}://{parsed.netloc}/api/tags", timeout_s=5)
        ).json()
        models = data.get("models", []) if isinstance(data, dict) else []
        return tuple(str(m.get("name", "")) for m in models if isinstance(m, dict))


class OllamaCheck(_Base):
    check_id = "ollama"
    title = "Ollama is running"
    HINTS = FixHints(
        general=(
            "Install Ollama from https://ollama.com and start it, or choose 'chat score only' "
            "in Settings > AI."
        ),
        windows="Run: winget install Ollama.Ollama",
        macos="Run: brew install ollama && ollama serve",
        linux="Run: curl -fsSL https://ollama.com/install.sh | sh",
        docker="Start the ollama service in docker-compose.yml and set [judge] base_url = http://ollama:11434/v1",
    )

    def __init__(
        self, platform: PlatformDetector, provider: SettingsProvider, models: OllamaModels
    ) -> None:
        super().__init__(platform)
        self._provider = provider
        self._models = models

    def run(self) -> CheckResult:
        ai = self._provider.current().ai
        if ai.judge_provider == JudgeProvider.HEURISTIC:
            return self._result(True, "AI scoring is off: clips are scored from chat only")
        try:
            installed = self._models.installed(ai.llm_base_url)
        except ExternalServiceError as exc:
            return self._result(False, f"cannot reach the model server: {exc}", self.HINTS)
        return self._result(True, f"{len(installed)} model(s) installed")


class LlmModelCheck(_Base):
    check_id = "llm_model"
    title = "The AI model is pulled"

    def __init__(
        self, platform: PlatformDetector, provider: SettingsProvider, models: OllamaModels
    ) -> None:
        super().__init__(platform)
        self._provider = provider
        self._models = models

    def run(self) -> CheckResult:
        ai = self._provider.current().ai
        if ai.judge_provider == JudgeProvider.HEURISTIC:
            return self._result(True, "not needed: AI scoring is off")
        try:
            installed = self._models.installed(ai.llm_base_url)
        except ExternalServiceError:
            return self._result(False, "cannot tell: the model server is not reachable")
        found = ai.llm_model in installed or f"{ai.llm_model}:latest" in installed
        hint = FixHints(general=f"Run: ollama pull {ai.llm_model}  (or use the Setup wizard).")
        return self._result(found, ai.llm_model if found else f"{ai.llm_model} is not pulled", hint)


class WhisperModelCheck(_Base):
    check_id = "whisper_model"
    title = "The speech model is downloaded"

    def __init__(
        self,
        platform: PlatformDetector,
        provider: SettingsProvider,
        is_cached: Callable[[str], bool],
    ) -> None:
        super().__init__(platform)
        self._provider = provider
        self._is_cached = is_cached

    def run(self) -> CheckResult:
        ai = self._provider.current().ai
        if not ai.transcribe_enabled:
            return self._result(True, "not needed: transcription is off")
        cached = self._is_cached(ai.whisper_model)
        hint = FixHints(
            general="It downloads on first use, or use the Setup wizard to fetch it now."
        )
        detail = ai.whisper_model if cached else f"{ai.whisper_model} is not downloaded yet"
        return self._result(cached, detail, hint)


class YouTubeCheck(_Base):
    check_id = "youtube"
    title = "yt-dlp can reach YouTube"
    severity = Severity.BLOCKER
    COOKIES = FixHints(
        general=(
            "YouTube asked yt-dlp to sign in (a bot check). In Settings > Live you can give yt-dlp "
            "cookies from your own account (a cookies.txt file or a browser name). Use only "
            "your own."
        )
    )
    NETWORK = FixHints(
        general="Check your internet connection and update yt-dlp (pip install -U yt-dlp)."
    )

    def __init__(self, platform: PlatformDetector, extract: Extractor) -> None:
        super().__init__(platform)
        self._extract = extract

    def run(self) -> CheckResult:
        try:
            self._extract(PROBE_VIDEO, {})
        except ExternalServiceError as exc:
            if any(marker in str(exc).lower() for marker in BOT_CHECK_MARKERS):
                return self._result(
                    False, "YouTube is asking for a sign-in (bot check)", self.COOKIES
                )
            return self._result(False, f"yt-dlp could not read YouTube: {exc}", self.NETWORK)
        return self._result(True, "YouTube answered")


class ChromiumCheck(_Base):
    check_id = "chromium"
    title = "Chromium for browser posting"
    HINTS = FixHints(
        general="Run: playwright install chromium",
        docker="The ViceCut image includes Chromium: rebuild or pull the image again.",
    )

    def __init__(
        self, platform: PlatformDetector, provider: SettingsProvider, installed: Callable[[], bool]
    ) -> None:
        super().__init__(platform)
        self._provider = provider
        self._installed = installed

    def run(self) -> CheckResult:
        needed = self._provider.current().publishing.mode == "browser"
        severity = Severity.BLOCKER if needed else Severity.INFO
        present = self._installed()
        if present:
            return self._result(True, "installed")
        detail = (
            "required by the browser posting mode"
            if needed
            else "not needed for dry run or the official API"
        )
        return self._result(False, detail, self.HINTS, severity)
