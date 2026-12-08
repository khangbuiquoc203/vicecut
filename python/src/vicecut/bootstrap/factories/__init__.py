"""Adapter factories (ADR 0002): the only place besides
the container where adapters are constructed. ``RealStudioAdapters`` talks to YouTube, Ollama and
the real database; ``DemoStudioAdapters`` fakes everything for UI work, E2E and screenshots."""

from __future__ import annotations

from typing import Protocol

from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.application.live_board import LiveBoard
from vicecut.application.maintenance import ClipFileStore, DiskUsage
from vicecut.application.ports import (
    AccountReadiness,
    AccountRepository,
    ChannelRepository,
    ClipReviewStore,
    Clock,
    EngineRuntime,
    IdFactory,
    JobLogRepository,
    JobRepository,
    PublicationStore,
    SettingsRepository,
)
from vicecut.application.ports.auth import CredentialStore, SecureRandom
from vicecut.application.ports.studio import ClipThumbnails
from vicecut.application.ports.videos import FoundVideoStore, VideoSearch
from vicecut.application.publish import PublishService
from vicecut.application.queries import StudioQueries
from vicecut.application.settings_runtime import SettingsHolder
from vicecut.application.use_cases.job_pools import JobScheduler
from vicecut.application.use_cases.jobs import JobHandler
from vicecut.application.use_cases.secrets import SecretService
from vicecut.application.use_cases.settings_tools import SettingsTools
from vicecut.bootstrap.factories.setup_parts import SetupParts
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.models import Channel


class StudioAdapters(Protocol):
    @property
    def clock(self) -> Clock: ...

    @property
    def ids(self) -> IdFactory: ...

    @property
    def events(self) -> InMemoryEventBus: ...

    @property
    def queries(self) -> StudioQueries: ...

    @property
    def review_store(self) -> ClipReviewStore: ...

    @property
    def job_repository(self) -> JobRepository: ...

    @property
    def job_log(self) -> JobLogRepository: ...

    @property
    def publish_service(self) -> PublishService: ...

    @property
    def publication_store(self) -> PublicationStore: ...

    @property
    def clip_files(self) -> ClipFileStore: ...

    @property
    def disk_usage(self) -> DiskUsage: ...

    @property
    def channel_repository(self) -> ChannelRepository: ...

    @property
    def live_board(self) -> LiveBoard: ...

    @property
    def account_repository(self) -> AccountRepository: ...

    @property
    def credentials(self) -> CredentialStore: ...

    @property
    def secure_random(self) -> SecureRandom: ...

    @property
    def account_readiness(self) -> AccountReadiness: ...

    def initial_accounts(self) -> tuple[str, ...]:
        """Imported into an empty account list on start (``config.toml`` for the real app)."""
        ...

    @property
    def settings_holder(self) -> SettingsHolder:
        """The snapshot the engine reads; Studio's SettingsService keeps it current."""
        ...

    @property
    def settings_repository(self) -> SettingsRepository: ...

    @property
    def secrets(self) -> SecretService: ...

    def initial_settings(self) -> AppSettings:
        """Imported into the database on the first run (config.toml for the real app)."""
        ...

    def settings_tools(self) -> SettingsTools: ...

    def clip_thumbnails(self) -> ClipThumbnails: ...

    def system_facts(self) -> tuple[tuple[str, str], ...]:
        """Read-only values that stay in config.toml (shown in Settings > System)."""
        ...

    def initial_watchlist(self) -> tuple[Channel, ...]:
        """Imported into an empty channel list on start (``config.toml`` for the real app)."""
        ...

    def engine_runtime(self) -> EngineRuntime: ...

    def setup_parts(self) -> SetupParts: ...

    def job_handlers(self) -> tuple[JobHandler, ...]: ...

    def job_scheduler(self) -> JobScheduler: ...

    @property
    def found_videos(self) -> FoundVideoStore: ...

    @property
    def video_search(self) -> VideoSearch: ...
