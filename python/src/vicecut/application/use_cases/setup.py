"""Use cases: setup wizard progress, the hardware-based model recommendation, model downloads."""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.application.ports import JobParams, SettingsProvider
from vicecut.application.ports.setup import (
    AppStateStore,
    HardwareDetector,
    ModelPuller,
    OllamaCatalog,
    WhisperDownloader,
)
from vicecut.application.use_cases.jobs import CancelToken, ProgressReporter
from vicecut.domain.errors import DomainError, ExternalServiceError
from vicecut.domain.hardware import HardwareProfile, ModelRecommendation, ModelRecommendationPolicy
from vicecut.domain.progress import StagePlan
from vicecut.domain.setup import SetupProgress, SetupStep

SETUP_KEY = "setup"
PULL_MODEL = "pull_model"
DOWNLOAD_WHISPER = "download_whisper"


class SetupService:
    """Wizard progress is stored as ``"<step>"`` or ``"done"`` under one key."""

    def __init__(self, store: AppStateStore, default_completed: bool = False) -> None:
        self._store = store
        self._default = SetupProgress(completed=True) if default_completed else SetupProgress()

    def progress(self) -> SetupProgress:
        raw = self._store.get(SETUP_KEY)
        if raw is None:
            return self._default
        if raw == "done":
            return SetupProgress().complete()
        try:
            return SetupProgress(SetupStep(raw))
        except ValueError:
            return self._default  # an unknown value from a newer version: start over

    def move_to(self, step: SetupStep) -> SetupProgress:
        progress = self.progress().move_to(step)
        self._store.set(SETUP_KEY, progress.step.value)
        return progress

    def complete(self) -> SetupProgress:
        self._store.set(SETUP_KEY, "done")
        return self.progress()

    def reopen(self) -> SetupProgress:
        self._store.set(SETUP_KEY, SetupStep.WELCOME.value)
        return self.progress()


@dataclass(frozen=True, slots=True)
class Advice:
    profile: HardwareProfile
    recommendation: ModelRecommendation


class ModelAdvisor:
    """Picks Whisper and LLM models for this machine (UC: Setup > AI models)."""

    def __init__(
        self,
        policy: ModelRecommendationPolicy,
        detector: HardwareDetector,
        catalog: OllamaCatalog,
        provider: SettingsProvider,
    ) -> None:
        self._policy = policy
        self._detector = detector
        self._catalog = catalog
        self._provider = provider

    def advise(self) -> Advice:
        profile = self._detector.detect(self._ollama_available())
        return Advice(profile, self._policy.recommend(profile))

    def installed_models(self) -> tuple[str, ...]:
        try:
            return self._catalog.installed(self._provider.current().ai.llm_base_url)
        except ExternalServiceError:
            return ()

    def _ollama_available(self) -> bool:
        try:
            self._catalog.installed(self._provider.current().ai.llm_base_url)
        except ExternalServiceError:
            return False
        return True


class PullModelJob:
    """Job: download an Ollama model; the wizard shows the progress through the job stream."""

    kind = PULL_MODEL
    stages: tuple[StagePlan, ...] = (StagePlan("download"),)

    def __init__(self, puller: ModelPuller, provider: SettingsProvider) -> None:
        self._puller = puller
        self._provider = provider

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        model = params.get("model", "").strip()
        if not model or any(c.isspace() for c in model) or len(model) > 100:
            raise DomainError("a model name such as qwen2.5:7b-instruct is required")
        base_url = self._provider.current().ai.llm_base_url

        def on_progress(fraction: float, step: str) -> None:
            cancel.raise_if_cancelled()
            progress(fraction, step)

        self._puller.pull(base_url, model, on_progress)
        return model


class DownloadWhisperJob:
    """Job: fetch the speech model now instead of during the first clip."""

    kind = DOWNLOAD_WHISPER
    stages: tuple[StagePlan, ...] = (StagePlan("download"),)

    def __init__(self, downloader: WhisperDownloader, provider: SettingsProvider) -> None:
        self._downloader = downloader
        self._provider = provider

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        model = params.get("model", "").strip() or self._provider.current().ai.whisper_model
        progress(0.1, f"Downloading {model} (this can take a few minutes)")
        cancel.raise_if_cancelled()
        self._downloader.download(model)
        return model
