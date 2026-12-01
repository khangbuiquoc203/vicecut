"""Health checks, hardware detection and model downloads, for the real app."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from vicecut.adapters.health.commands import OsPlatform, SubprocessRunner
from vicecut.adapters.health.hardware import detect_hardware
from vicecut.adapters.health.services import (
    ChromiumCheck,
    LlmModelCheck,
    OllamaCheck,
    OllamaModels,
    WhisperModelCheck,
    YouTubeCheck,
)
from vicecut.adapters.health.system import (
    DataDirCheck,
    DenoCheck,
    DiskSpaceCheck,
    FfmpegCheck,
    FontCheck,
    GpuCheck,
    GpuSpeechCheck,
)
from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.llm.pull import OllamaPuller
from vicecut.adapters.media.cuda_libraries import missing_libraries
from vicecut.adapters.media.models import (
    FasterWhisperDownloader,
    chromium_installed,
    whisper_model_cached,
)
from vicecut.adapters.youtube.ytdlp import Extractor
from vicecut.application.ports import SettingsProvider
from vicecut.application.ports.health import HealthCheck
from vicecut.application.ports.setup import (
    AppStateStore,
    HardwareDetector,
    ModelPuller,
    OllamaCatalog,
    WhisperDownloader,
)
from vicecut.bootstrap.factories.pipeline import BASE_ALLOWED_HOSTS
from vicecut.domain.hardware import HardwareProfile


@dataclass(frozen=True, slots=True)
class SetupParts:
    """Everything the health page and the setup wizard need from the outside world."""

    state: AppStateStore
    detector: HardwareDetector
    catalog: OllamaCatalog
    puller: ModelPuller
    whisper: WhisperDownloader
    checks: tuple[HealthCheck, ...]
    done_by_default: bool


@dataclass(frozen=True, slots=True)
class RealEnvironment:
    provider: SettingsProvider
    data_dir: Path
    fonts_dir: str
    extract: Extractor
    state: AppStateStore


class _RealDetector:
    def __init__(self, runner: SubprocessRunner) -> None:
        self._runner = runner

    def detect(self, ollama_available: bool) -> HardwareProfile:
        return detect_hardware(self._runner, ollama_available)


def _http_for(host: str) -> UrllibHttpClient:
    return UrllibHttpClient(BASE_ALLOWED_HOSTS | {host})  # the model server the user configured


def real_setup_parts(env: RealEnvironment) -> SetupParts:
    platform, runner = OsPlatform(), SubprocessRunner()
    models = OllamaModels(_http_for)
    system_fonts = (
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" if os.name == "nt" else None
    )
    checks: tuple[HealthCheck, ...] = (
        FfmpegCheck(platform, runner),
        FontCheck(platform, Path(env.fonts_dir) if env.fonts_dir else None, system_fonts),
        DataDirCheck(platform, env.data_dir),
        DiskSpaceCheck(platform, env.data_dir),
        OllamaCheck(platform, env.provider, models),
        LlmModelCheck(platform, env.provider, models),
        WhisperModelCheck(platform, env.provider, whisper_model_cached),
        DenoCheck(platform, runner),
        YouTubeCheck(platform, env.extract),
        ChromiumCheck(platform, env.provider, chromium_installed),
        GpuCheck(platform, runner),
        GpuSpeechCheck(platform, runner, missing_libraries),
    )
    return SetupParts(
        state=env.state,
        detector=_RealDetector(runner),
        catalog=models,
        puller=OllamaPuller(_http_for),
        whisper=FasterWhisperDownloader(),
        checks=checks,
        done_by_default=False,
    )
