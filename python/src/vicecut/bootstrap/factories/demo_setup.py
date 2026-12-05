"""Simulated health checks, hardware and model downloads for ``vicecut serve --demo``.

The demo behaves like a fresh machine so the setup wizard can be tried and tested without touching
anything real: ffmpeg is "missing" until the second check, and the AI model is "missing" until its
(pretend) download has finished.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from vicecut.application.ports.health import HealthCheck
from vicecut.application.ports.setup import AppStateStore, ProgressCallback
from vicecut.bootstrap.factories.setup_parts import SetupParts
from vicecut.domain.hardware import GpuInfo, HardwareProfile
from vicecut.domain.health import CheckResult, Severity

DEMO_MODEL = "qwen2.5:7b-instruct"
_STEPS = ("pulling manifest", "pulling model layers", "verifying sha256 digest", "writing manifest")


@dataclass
class DemoWorld:
    """What the pretend machine has installed; shared by the checks and the pretend downloads."""

    step_s: float = 0.4
    runs: int = 0
    model_pulled: bool = False
    whisper_downloaded: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)


class _Check:
    def __init__(self, check_id: str, title: str, severity: Severity, world: DemoWorld) -> None:
        self.check_id = check_id
        self._title = title
        self._severity = severity
        self._world = world

    def result(self, passed: bool, detail: str, hint: str = "") -> CheckResult:
        return CheckResult(self.check_id, self._title, self._severity, passed, detail, hint)


class _Fixed(_Check):
    def __init__(self, check_id: str, title: str, detail: str, world: DemoWorld) -> None:
        super().__init__(check_id, title, Severity.WARNING, world)
        self._detail = detail

    def run(self) -> CheckResult:
        return self.result(True, self._detail)


class _DemoFfmpeg(_Check):
    """Fails on the first run, passes afterwards: 'install it, then Check again'."""

    def __init__(self, world: DemoWorld) -> None:
        super().__init__("ffmpeg", "ffmpeg (6+, with libass and libx264)", Severity.BLOCKER, world)

    def run(self) -> CheckResult:
        with self._world.lock:
            self._world.runs += 1
            first = self._world.runs == 1
        if first:
            return self.result(
                False, "ffmpeg was not found", "Run: winget install Gyan.FFmpeg  (demo)"
            )
        return self.result(True, "ffmpeg version 7.1 (demo)")


class _DemoModel(_Check):
    def __init__(self, world: DemoWorld) -> None:
        super().__init__("llm_model", "The AI model is pulled", Severity.WARNING, world)

    def run(self) -> CheckResult:
        if self._world.model_pulled:
            return self.result(True, DEMO_MODEL)
        return self.result(False, f"{DEMO_MODEL} is not pulled", f"Run: ollama pull {DEMO_MODEL}")


class _DemoWhisper(_Check):
    def __init__(self, world: DemoWorld) -> None:
        super().__init__("whisper_model", "The speech model is downloaded", Severity.WARNING, world)

    def run(self) -> CheckResult:
        if self._world.whisper_downloaded:
            return self.result(True, "large-v3")
        return self.result(False, "large-v3 is not downloaded yet", "It downloads on first use.")


class _DemoGpu(_Check):
    def __init__(self, world: DemoWorld) -> None:
        super().__init__("gpu", "NVIDIA GPU (CUDA)", Severity.INFO, world)

    def run(self) -> CheckResult:
        return self.result(True, "NVIDIA GeForce RTX 4070, 12282 MiB (demo)")


def demo_checks(world: DemoWorld) -> tuple[HealthCheck, ...]:
    return (
        _DemoFfmpeg(world),
        _Fixed("font", "Vietnamese subtitle font", "Be Vietnam Pro found (demo)", world),
        _Fixed("data_dir", "Data folder is writable", "demo data folder is writable", world),
        _Fixed("disk_space", "At least 20 GB free", "142 GB free (demo)", world),
        _Fixed("ollama", "Ollama is running", "demo model server answered", world),
        _DemoModel(world),
        _DemoWhisper(world),
        _Fixed("youtube", "yt-dlp can reach YouTube", "YouTube answered (demo)", world),
        _DemoGpu(world),
    )


class DemoDetector:
    def detect(self, ollama_available: bool) -> HardwareProfile:
        return HardwareProfile(16, 32.0, GpuInfo("NVIDIA GeForce RTX 4070", 12.0), ollama_available)


class DemoCatalog:
    def __init__(self, world: DemoWorld) -> None:
        self._world = world

    def installed(self, base_url: str) -> tuple[str, ...]:
        return (DEMO_MODEL,) if self._world.model_pulled else ()


class DemoPuller:
    def __init__(self, world: DemoWorld) -> None:
        self._world = world

    def pull(self, base_url: str, model: str, on_progress: ProgressCallback) -> None:
        for index in range(1, 11):
            time.sleep(self._world.step_s / 2)
            on_progress(index / 10, _STEPS[min(index // 3, len(_STEPS) - 1)])
        self._world.model_pulled = True


class DemoWhisperDownloader:
    def __init__(self, world: DemoWorld) -> None:
        self._world = world

    def download(self, model: str) -> None:
        time.sleep(self._world.step_s * 2)
        self._world.whisper_downloaded = True


def demo_setup_parts(state: AppStateStore, world: DemoWorld, first_run: bool) -> SetupParts:
    return SetupParts(
        state=state,
        detector=DemoDetector(),
        catalog=DemoCatalog(world),
        puller=DemoPuller(world),
        whisper=DemoWhisperDownloader(world),
        checks=demo_checks(world),
        done_by_default=not first_run,
    )
