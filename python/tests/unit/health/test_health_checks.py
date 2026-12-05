"""Health domain, registry and the individual checks (with fake commands and fake services)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.health.hardware import detect_hardware
from vicecut.adapters.health.services import (
    BOT_CHECK_MARKERS,
    ChromiumCheck,
    LlmModelCheck,
    OllamaCheck,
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
from vicecut.application.ports import SettingsProvider
from vicecut.application.ports.health import CommandResult
from vicecut.application.settings_runtime import StaticSettings
from vicecut.application.use_cases.health import HealthRegistry, HealthService
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import DomainError, ExternalServiceError
from vicecut.domain.health import (
    CheckResult,
    FixHints,
    HealthReport,
    HealthState,
    Platform,
    Severity,
    overall_state,
)


class FixedPlatform:
    def __init__(self, platform: Platform = Platform.LINUX) -> None:
        self._platform = platform

    def platform(self) -> Platform:
        return self._platform


PLATFORM = FixedPlatform()


class FakeRunner:
    """Answers by program name; a missing key means "program not installed"."""

    def __init__(self, outputs: Mapping[str, str]) -> None:
        self.outputs = dict(outputs)
        self.calls: list[tuple[str, ...]] = []

    def run(self, args: Sequence[str], timeout_s: float) -> CommandResult:
        self.calls.append(tuple(args))
        key = " ".join(args[:2]) if args[0] == "ffmpeg" else args[0]
        if key not in self.outputs:
            raise ExternalServiceError(f"{args[0]} was not found")
        return CommandResult(0, self.outputs[key], "")


GOOD_FFMPEG = {
    "ffmpeg -version": "ffmpeg version 7.1 Copyright (c) 2000-2024",
    "ffmpeg -hide_banner": " T.. subtitles  V->V  Render text subtitles\n V....D libx264  H.264",
}


class FfmpegRunner(FakeRunner):
    def run(self, args: Sequence[str], timeout_s: float) -> CommandResult:
        self.calls.append(tuple(args))
        if args[0] != "ffmpeg":
            raise ExternalServiceError(f"{args[0]} was not found")
        if "-version" in args:
            return CommandResult(0, self.outputs["version"], "")
        return CommandResult(0, self.outputs["filters"] + self.outputs["encoders"], "")


def holder(**overrides: Any) -> SettingsProvider:
    settings = AppSettings()
    for section, values in overrides.items():
        settings = replace(settings, **{section: replace(getattr(settings, section), **values)})
    return StaticSettings(settings)


class TestDomain:
    def result(self, severity: Severity, passed: bool) -> CheckResult:
        return CheckResult("c", "Check", severity, passed, "detail")

    def test_a_passing_check_is_ok_whatever_its_severity(self) -> None:
        assert self.result(Severity.BLOCKER, True).state is HealthState.OK

    @pytest.mark.parametrize("severity", list(Severity))
    def test_a_failing_check_shows_its_severity(self, severity: Severity) -> None:
        assert self.result(severity, False).state.value == severity.value

    def test_overall_is_the_worst_state(self) -> None:
        ok, info = self.result(Severity.INFO, True), self.result(Severity.INFO, False)
        warn, block = self.result(Severity.WARNING, False), self.result(Severity.BLOCKER, False)
        assert overall_state([]) is HealthState.OK
        assert overall_state([ok, info]) is HealthState.INFO
        assert overall_state([ok, info, warn]) is HealthState.WARNING
        assert overall_state([warn, block, ok]) is HealthState.BLOCKER

    def test_can_start_only_without_blockers(self) -> None:
        now = FakeClock().now()
        assert HealthReport(now, (self.result(Severity.WARNING, False),)).can_start
        assert not HealthReport(now, (self.result(Severity.BLOCKER, False),)).can_start

    def test_hints_fall_back_to_the_general_text(self) -> None:
        hints = FixHints(general="generic", windows="win")
        assert hints.for_platform(Platform.WINDOWS) == "win"
        assert hints.for_platform(Platform.DOCKER) == "generic"

    def test_a_result_needs_an_id_and_title(self) -> None:
        with pytest.raises(DomainError):
            CheckResult(" ", "t", Severity.INFO, True, "")


class Boom:
    check_id = "boom"

    def run(self) -> CheckResult:
        raise RuntimeError("kaboom")


class Fine:
    def __init__(self, check_id: str = "fine") -> None:
        self.check_id = check_id

    def run(self) -> CheckResult:
        return CheckResult(self.check_id, "Fine", Severity.INFO, True, "ok")


class TestRegistry:
    def test_a_crashing_check_becomes_a_failed_result(self) -> None:
        service = HealthService(HealthRegistry([Boom(), Fine()]), FakeClock())
        steps: list[str] = []
        report = service.run(lambda fraction, step: steps.append(step))
        crashed = report.results[0]
        assert (
            not crashed.passed
            and "kaboom" in crashed.detail
            and crashed.severity is Severity.WARNING
        )
        assert report.results[1].passed
        assert steps == ["Checking boom", "Checking fine"]

    def test_the_latest_report_is_remembered(self) -> None:
        service = HealthService(HealthRegistry([Fine()]), FakeClock())
        assert service.latest() is None
        report = service.run()
        assert service.latest() is report

    def test_duplicate_ids_are_refused(self) -> None:
        with pytest.raises(ValueError, match="duplicate"):
            HealthRegistry([Fine("a"), Fine("a")])


class TestSystemChecks:
    def ffmpeg(
        self,
        version: str = "ffmpeg version 7.1",
        filters: str = " subtitles ",
        encoders: str = " libx264 ",
    ) -> CheckResult:
        runner = FfmpegRunner({"version": version, "filters": filters, "encoders": encoders})
        return FfmpegCheck(PLATFORM, runner).run()

    def test_a_good_ffmpeg_passes(self) -> None:
        assert self.ffmpeg().passed

    @pytest.mark.parametrize(
        ("kwargs", "expected"),
        [
            ({"version": "ffmpeg version 5.1.2"}, "older than 6"),
            ({"filters": " scale "}, "libass"),
            ({"encoders": " aac "}, "libx264"),
        ],
    )
    def test_each_problem_is_named(self, kwargs: dict[str, str], expected: str) -> None:
        result = self.ffmpeg(**kwargs)
        assert (
            not result.passed and expected in result.detail and result.severity is Severity.BLOCKER
        )

    def test_git_builds_without_a_version_number_pass(self) -> None:
        assert self.ffmpeg(version="ffmpeg version N-117000-gabcdef").passed

    def test_missing_ffmpeg_is_a_blocker_with_a_platform_hint(self) -> None:
        check = FfmpegCheck(FixedPlatform(Platform.WINDOWS), FakeRunner({}))
        result = check.run()
        assert not result.passed and "winget" in result.fix_hint and "not found" in result.detail
        assert "brew" in FfmpegCheck(FixedPlatform(Platform.MACOS), FakeRunner({})).run().fix_hint

    def test_deno(self) -> None:
        assert (
            DenoCheck(PLATFORM, FakeRunner({"deno": "deno 2.1.0\nv8 13"})).run().detail
            == "deno 2.1.0"
        )
        assert not DenoCheck(PLATFORM, FakeRunner({})).run().passed

    def test_gpu_is_informational(self) -> None:
        found = GpuCheck(
            PLATFORM, FakeRunner({"nvidia-smi": "NVIDIA GeForce RTX 4060 Ti, 16380 MiB\n"})
        ).run()
        missing = GpuCheck(PLATFORM, FakeRunner({})).run()
        assert found.passed and "4060" in found.detail
        assert not missing.passed and missing.severity is Severity.INFO

    def test_data_dir_must_be_writable(self, tmp_path: Path) -> None:
        assert DataDirCheck(PLATFORM, tmp_path / "new").run().passed
        blocker = tmp_path / "file"
        blocker.write_text("x", encoding="utf-8")
        result = DataDirCheck(PLATFORM, blocker / "inside").run()
        assert not result.passed and result.severity is Severity.BLOCKER

    def test_disk_space(self, tmp_path: Path) -> None:
        assert DiskSpaceCheck(PLATFORM, tmp_path).run().detail.endswith("GB free")

    def test_fonts_are_found_in_the_configured_folder(self, tmp_path: Path) -> None:
        (tmp_path / "BeVietnamPro-Bold.ttf").write_bytes(b"x")
        assert FontCheck(PLATFORM, tmp_path, None).run().passed

    def test_no_fonts_anywhere(self, tmp_path: Path) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()
        result = FontCheck(PLATFORM, empty, empty).run()
        if not result.passed:  # a Linux box may still have /usr/share/fonts
            assert result.severity is Severity.WARNING and result.fix_hint


class FakeModels:
    def __init__(self, installed: tuple[str, ...] | None) -> None:
        self._installed = installed

    def installed(self, base_url: str) -> tuple[str, ...]:
        if self._installed is None:
            raise ExternalServiceError("connection refused")
        return self._installed


class TestServiceChecks:
    def models(self, installed: tuple[str, ...] | None) -> FakeModels:
        return FakeModels(installed)

    def test_ollama_reachable(self) -> None:
        result = OllamaCheck(PLATFORM, holder(), self.models(("a",))).run()
        assert result.passed and "1 model" in result.detail

    def test_ollama_unreachable_explains_how_to_fix_it(self) -> None:
        result = OllamaCheck(FixedPlatform(Platform.DOCKER), holder(), self.models(None)).run()
        assert not result.passed and "docker-compose" in result.fix_hint

    def test_without_ai_scoring_neither_check_matters(self) -> None:
        provider = holder(ai={"judge_provider": "heuristic"})
        assert OllamaCheck(PLATFORM, provider, self.models(None)).run().passed
        assert LlmModelCheck(PLATFORM, provider, self.models(None)).run().passed

    def test_the_model_must_be_pulled(self) -> None:
        provider = holder(ai={"llm_model": "qwen2.5:7b-instruct"})
        assert LlmModelCheck(PLATFORM, provider, self.models(("qwen2.5:7b-instruct",))).run().passed
        assert (
            LlmModelCheck(PLATFORM, holder(ai={"llm_model": "x"}), self.models(("x:latest",)))
            .run()
            .passed
        )
        missing = LlmModelCheck(PLATFORM, provider, self.models(("other",))).run()
        assert not missing.passed and "ollama pull qwen2.5:7b-instruct" in missing.fix_hint
        assert not LlmModelCheck(PLATFORM, provider, self.models(None)).run().passed

    def test_whisper_model_cache(self) -> None:
        assert WhisperModelCheck(PLATFORM, holder(), lambda m: True).run().passed
        absent = WhisperModelCheck(PLATFORM, holder(), lambda m: False).run()
        assert not absent.passed and "not downloaded" in absent.detail
        off = holder(ai={"transcribe_enabled": False})
        assert WhisperModelCheck(PLATFORM, off, lambda m: False).run().passed

    def test_youtube_reachable(self) -> None:
        assert YouTubeCheck(PLATFORM, lambda url, options: {"id": "x"}).run().passed

    def test_the_bot_check_points_to_cookies(self) -> None:
        def blocked(url: str, options: Mapping[str, Any]) -> Mapping[str, Any]:
            raise ExternalServiceError("ERROR: Sign in to confirm you are not a bot")

        result = YouTubeCheck(PLATFORM, blocked).run()
        assert not result.passed and result.severity is Severity.BLOCKER
        assert "cookies" in result.fix_hint and "Settings > Live" in result.fix_hint
        assert all(marker == marker.lower() for marker in BOT_CHECK_MARKERS)

    def test_other_youtube_failures_point_to_the_network(self) -> None:
        def down(url: str, options: Mapping[str, Any]) -> Mapping[str, Any]:
            raise ExternalServiceError("Unable to download webpage: timed out")

        result = YouTubeCheck(PLATFORM, down).run()
        assert "internet" in result.fix_hint and "timed out" in result.detail

    def test_chromium_matters_only_for_browser_posting(self) -> None:
        dry = ChromiumCheck(PLATFORM, holder(), lambda: False).run()
        assert not dry.passed and dry.severity is Severity.INFO
        browser = ChromiumCheck(
            PLATFORM, holder(publishing={"mode": "browser"}), lambda: False
        ).run()
        assert browser.severity is Severity.BLOCKER and "playwright install" in browser.fix_hint
        assert ChromiumCheck(PLATFORM, holder(), lambda: True).run().passed


class TestHardware:
    def test_reads_the_gpu_from_nvidia_smi(self) -> None:
        runner = FakeRunner({"nvidia-smi": "NVIDIA GeForce RTX 4060 Ti, 16380\n"})
        profile = detect_hardware(runner, ollama_available=True)
        assert profile.gpu is not None and profile.gpu.name == "NVIDIA GeForce RTX 4060 Ti"
        assert round(profile.gpu.vram_gb) == 16 and profile.ollama_available and profile.ram_gb > 0

    def test_no_gpu_without_nvidia_smi_or_with_garbage_output(self) -> None:
        assert detect_hardware(FakeRunner({}), False).gpu is None
        assert detect_hardware(FakeRunner({"nvidia-smi": "weird output"}), False).gpu is None


GPU_FOUND = {"nvidia-smi": "NVIDIA GeForce RTX 4060 Ti, 16380 MiB\n"}


class TestGpuSpeech:
    WINDOWS = FixedPlatform(Platform.WINDOWS)

    def test_missing_cuda_libraries_are_named_with_the_fix(self) -> None:
        missing = ["cublas64_12.dll"]
        result = GpuSpeechCheck(self.WINDOWS, FakeRunner(GPU_FOUND), lambda: missing).run()
        assert not result.passed and "cublas64_12.dll" in result.detail
        assert "vicecut[gpu]" in result.fix_hint

    def test_found_libraries_pass(self) -> None:
        assert GpuSpeechCheck(self.WINDOWS, FakeRunner(GPU_FOUND), list).run().passed

    def test_without_a_gpu_or_off_windows_there_is_nothing_to_check(self) -> None:
        def never() -> list[str]:
            raise AssertionError("not checked")

        assert GpuSpeechCheck(self.WINDOWS, FakeRunner({}), never).run().passed
        assert GpuSpeechCheck(PLATFORM, FakeRunner(GPU_FOUND), never).run().passed
