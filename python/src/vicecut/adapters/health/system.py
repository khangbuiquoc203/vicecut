"""Health checks about this machine: ffmpeg, deno, fonts, disk, GPU and its speech libraries."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path

from vicecut.application.ports.health import CommandRunner, PlatformDetector
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.health import CheckResult, FixHints, Platform, Severity

MIN_FFMPEG_MAJOR = 6
MIN_FREE_GB = 20.0
_VERSION = re.compile(r"ffmpeg version [nN]?(\d+)")
_FONT_SUFFIXES = {".ttf", ".otf", ".ttc"}


class _Base:
    check_id = ""
    title = ""
    severity = Severity.WARNING

    def __init__(self, platform: PlatformDetector) -> None:
        self._platform = platform

    def _result(self, passed: bool, detail: str, hints: FixHints | None = None) -> CheckResult:
        hint = "" if passed or hints is None else hints.for_platform(self._platform.platform())
        return CheckResult(self.check_id, self.title, self.severity, passed, detail, hint)


class FfmpegCheck(_Base):
    check_id = "ffmpeg"
    title = "ffmpeg (6+, with libass and libx264)"
    severity = Severity.BLOCKER
    HINTS = FixHints(
        general="Install ffmpeg 6 or newer with libass and libx264.",
        windows="Run: winget install Gyan.FFmpeg  (then open a new terminal).",
        macos="Run: brew install ffmpeg",
        linux="Run: sudo apt install ffmpeg  (or your distribution's package).",
        docker="The ViceCut image includes ffmpeg: rebuild or pull the image again.",
    )

    def __init__(self, platform: PlatformDetector, runner: CommandRunner) -> None:
        super().__init__(platform)
        self._runner = runner

    def run(self) -> CheckResult:
        try:
            version = self._runner.run(["ffmpeg", "-version"], 10).stdout
            filters = self._runner.run(["ffmpeg", "-hide_banner", "-filters"], 10).stdout
            encoders = self._runner.run(["ffmpeg", "-hide_banner", "-encoders"], 10).stdout
        except ExternalServiceError as exc:
            return self._result(False, str(exc), self.HINTS)
        problems = _ffmpeg_problems(version, filters, encoders)
        first_line = version.splitlines()[0] if version else "ffmpeg"
        return self._result(not problems, "; ".join(problems) or first_line, self.HINTS)


def _ffmpeg_problems(version: str, filters: str, encoders: str) -> list[str]:
    problems = []
    match = _VERSION.search(version)  # git builds ("N-12345-g...") have no number: let them pass
    if match and int(match.group(1)) < MIN_FFMPEG_MAJOR:
        problems.append(f"version {match.group(1)} is older than {MIN_FFMPEG_MAJOR}")
    if not re.search(r"\bsubtitles\b", filters):
        problems.append("built without libass (no subtitles filter)")
    if "libx264" not in encoders:
        problems.append("built without libx264")
    return problems


class DenoCheck(_Base):
    check_id = "deno"
    title = "deno (lets yt-dlp read YouTube)"
    HINTS = FixHints(
        general="Install deno and make sure it is on PATH.",
        windows="Run: winget install DenoLand.Deno  (then open a new terminal).",
        macos="Run: brew install deno",
        linux="Run: curl -fsSL https://deno.land/install.sh | sh  (or your package manager).",
        docker="Add deno to the image (it is not installed in the default one).",
    )

    def __init__(self, platform: PlatformDetector, runner: CommandRunner) -> None:
        super().__init__(platform)
        self._runner = runner

    def run(self) -> CheckResult:
        try:
            out = self._runner.run(["deno", "--version"], 10).stdout
        except ExternalServiceError as exc:
            return self._result(False, str(exc), self.HINTS)
        return self._result(True, out.splitlines()[0] if out else "deno")


class FontCheck(_Base):
    check_id = "font"
    title = "Vietnamese subtitle font"
    HINTS = FixHints(
        general=(
            "Put a font with Vietnamese diacritics (Be Vietnam Pro, Noto Sans) in the fonts folder."
        ),
        linux="Run: sudo apt install fonts-noto-core",
        docker="The ViceCut image includes Noto fonts: rebuild or pull the image again.",
    )

    def __init__(
        self, platform: PlatformDetector, fonts_dir: Path | None, system_fonts: Path | None = None
    ) -> None:
        super().__init__(platform)
        self._folders = [fonts_dir, system_fonts, Path("/usr/share/fonts")]

    def run(self) -> CheckResult:
        for folder in self._folders:
            found = _font_files(folder)
            if found and folder is not None:
                return self._result(True, f"font files found in {folder.name or folder}")
        return self._result(False, "no font files found", self.HINTS)


def _font_files(folder: Path | None) -> list[Path]:
    if folder is None or not folder.is_dir():
        return []
    return [p for p in folder.rglob("*") if p.suffix.lower() in _FONT_SUFFIXES][:5]


class DataDirCheck(_Base):
    check_id = "data_dir"
    title = "Data folder is writable"
    severity = Severity.BLOCKER
    HINTS = FixHints(general="Choose a data_dir you can write to (config.toml [app] data_dir).")

    def __init__(self, platform: PlatformDetector, data_dir: Path) -> None:
        super().__init__(platform)
        self._dir = data_dir

    def run(self) -> CheckResult:
        probe = self._dir / ".vicecut-write-test"
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError as exc:
            return self._result(
                False, f"cannot write to the data folder: {exc.strerror}", self.HINTS
            )
        return self._result(True, f"{self._dir.name} is writable")


class DiskSpaceCheck(_Base):
    check_id = "disk_space"
    title = f"At least {MIN_FREE_GB:.0f} GB free"
    HINTS = FixHints(general="Free some space or move data_dir to a bigger disk.")

    def __init__(self, platform: PlatformDetector, data_dir: Path) -> None:
        super().__init__(platform)
        self._dir = data_dir

    def run(self) -> CheckResult:
        probe = self._dir if self._dir.exists() else self._dir.parent
        try:
            free_gb = shutil.disk_usage(probe).free / 1024**3
        except OSError as exc:
            return self._result(False, f"cannot read disk usage: {exc.strerror}", self.HINTS)
        return self._result(free_gb >= MIN_FREE_GB, f"{free_gb:.0f} GB free", self.HINTS)


class GpuCheck(_Base):
    check_id = "gpu"
    title = "NVIDIA GPU (CUDA)"
    severity = Severity.INFO

    def __init__(self, platform: PlatformDetector, runner: CommandRunner) -> None:
        super().__init__(platform)
        self._runner = runner

    def run(self) -> CheckResult:
        try:
            out = self._runner.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], 10
            ).stdout.strip()
        except ExternalServiceError:
            return self._result(False, "none detected: transcription runs on the CPU (slower)")
        return self._result(bool(out), out.splitlines()[0] if out else "none detected")


class GpuSpeechCheck(_Base):
    """On Windows the GPU speech model loads cuBLAS and cuDNN by name; without them the first
    transcription fails and the model cannot be used again until ViceCut restarts."""

    check_id = "gpu_speech"
    title = "GPU libraries for the speech model"
    HINTS = FixHints(
        general='Run: pip install "vicecut[gpu]", then restart ViceCut '
        "(or set the speech device to CPU in Settings).",
    )

    def __init__(
        self, platform: PlatformDetector, runner: CommandRunner, missing: Callable[[], list[str]]
    ) -> None:
        super().__init__(platform)
        self._gpu = GpuCheck(platform, runner)
        self._missing = missing

    def run(self) -> CheckResult:
        if self._platform.platform() is not Platform.WINDOWS:
            return self._result(True, "checked on Windows only")
        if not self._gpu.run().passed:
            return self._result(True, "no NVIDIA GPU: speech runs on the CPU")
        missing = self._missing()
        if missing:
            return self._result(False, f"not found: {', '.join(missing)}", self.HINTS)
        return self._result(True, "cuBLAS and cuDNN found")
