"""What the web adapter is given by the composition root (no adapter is built here)."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.application.job_requests import JobRequests
from vicecut.application.live_board import LiveBoard
from vicecut.application.maintenance import StorageService
from vicecut.application.ports import Clock, JobLogRepository, JobRepository
from vicecut.application.ports.studio import ClipThumbnails
from vicecut.application.queries import StudioQueries
from vicecut.application.use_cases.accounts import AccountService
from vicecut.application.use_cases.auth import AuthService
from vicecut.application.use_cases.channels import ChannelService
from vicecut.application.use_cases.clips import ClipReviewService
from vicecut.application.use_cases.engine import EngineController
from vicecut.application.use_cases.health import HealthService
from vicecut.application.use_cases.jobs import JobRegistry, JobRunner
from vicecut.application.use_cases.publications import PublicationActions
from vicecut.application.use_cases.secrets import SecretService
from vicecut.application.use_cases.settings import SettingsService
from vicecut.application.use_cases.settings_tools import SettingsTools
from vicecut.application.use_cases.setup import ModelAdvisor, SetupService
from vicecut.application.videos import FoundVideoService


@dataclass(frozen=True, slots=True)
class WebDeps:
    engine: EngineController
    jobs: JobRunner
    job_registry: JobRegistry
    job_repository: JobRepository
    job_log: JobLogRepository
    queries: StudioQueries
    review: ClipReviewService
    channels: ChannelService
    accounts: AccountService
    auth: AuthService
    health: HealthService
    setup: SetupService
    advisor: ModelAdvisor
    live_board: LiveBoard
    settings: SettingsService
    secrets: SecretService
    settings_tools: SettingsTools
    system_facts: tuple[tuple[str, str], ...]
    events: InMemoryEventBus
    clock: Clock
    version: str
    demo: bool
    videos: FoundVideoService
    job_requests: JobRequests
    thumbnails: ClipThumbnails
    publications: PublicationActions
    storage: StorageService


def web_deps(request: Request) -> WebDeps:
    deps: WebDeps = request.app.state.deps
    return deps
