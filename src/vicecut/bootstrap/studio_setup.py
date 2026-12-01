"""Studio's health, setup-wizard and model-download services, built from an adapter factory."""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.application.use_cases.health import HealthCheckJob, HealthRegistry, HealthService
from vicecut.application.use_cases.jobs import JobRegistry
from vicecut.application.use_cases.setup import (
    DownloadWhisperJob,
    ModelAdvisor,
    PullModelJob,
    SetupService,
)
from vicecut.bootstrap.factories import StudioAdapters
from vicecut.bootstrap.model_policy import shipped_policy


@dataclass(frozen=True, slots=True)
class SetupServices:
    health: HealthService
    setup: SetupService
    advisor: ModelAdvisor


def build_setup_services(adapters: StudioAdapters, registry: JobRegistry) -> SetupServices:
    """Also registers the three jobs they run (health check, model pull, speech-model download)."""
    parts = adapters.setup_parts()
    provider = adapters.settings_holder
    health = HealthService(HealthRegistry(parts.checks), adapters.clock)
    registry.register(HealthCheckJob(health))
    registry.register(PullModelJob(parts.puller, provider))
    registry.register(DownloadWhisperJob(parts.whisper, provider))
    advisor = ModelAdvisor(shipped_policy(), parts.detector, parts.catalog, provider)
    return SetupServices(health, SetupService(parts.state, parts.done_by_default), advisor)
