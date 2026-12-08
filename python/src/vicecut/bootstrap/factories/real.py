"""Real adapters for ``vicecut serve``: the engine container's pieces plus Studio's storage."""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

from vicecut.adapters.auth.credentials import (
    EnvironmentCredentialStore,
    OsRandom,
    credential_store,
)
from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.llm.probe import HttpLlmProbe
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.preview import FfmpegFramePreviewer
from vicecut.adapters.media.thumbnails import ClipThumbnails
from vicecut.adapters.notify import TelegramTestMessenger
from vicecut.adapters.storage.data_folder import ClipFiles, DataFolderUsage
from vicecut.adapters.storage.sqlite import Database, SqliteStore
from vicecut.adapters.storage.sqlite.account_store import SqliteAccountRepository
from vicecut.adapters.storage.sqlite.app_state_store import SqliteAppStateStore
from vicecut.adapters.storage.sqlite.channel_store import SqliteChannelRepository
from vicecut.adapters.storage.sqlite.found_video_store import SqliteFoundVideoStore
from vicecut.adapters.storage.sqlite.scan_log import SqliteScanLog
from vicecut.adapters.storage.sqlite.settings_store import SqliteSettingsRepository
from vicecut.adapters.storage.sqlite.studio_queries import SqliteStudioQueries
from vicecut.adapters.storage.sqlite.studio_store import (
    SqliteClipReviewStore,
    SqliteJobLog,
    SqliteJobRepository,
)
from vicecut.adapters.system import SystemClock, UuidFactory
from vicecut.adapters.tiktok.readiness import FsAccountReadiness
from vicecut.adapters.youtube.video_search import YtDlpVideoSearch
from vicecut.application.live_board import LiveBoard
from vicecut.application.publish import PublishService
from vicecut.application.queries import ClipFilter
from vicecut.application.settings_runtime import SettingsHolder
from vicecut.application.use_cases.job_handlers import RehookClipJob, ScanVodJob
from vicecut.application.use_cases.job_pools import JobPools, JobScheduler
from vicecut.application.use_cases.jobs import JobHandler
from vicecut.application.use_cases.secrets import SecretService
from vicecut.application.use_cases.settings_tools import SettingsTools, SettingsToolsDeps
from vicecut.bootstrap.container import Container
from vicecut.bootstrap.engine_runtime import EngineParts, ThreadedEngineRuntime, engine_parts
from vicecut.bootstrap.factories.pipeline import BASE_ALLOWED_HOSTS
from vicecut.bootstrap.factories.setup_parts import RealEnvironment, SetupParts, real_setup_parts
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.models import Channel

DB_FILE = "vicecut.db"
PREVIEW_TIMEOUT_S = 30
THUMBNAIL_TIMEOUT_S = 30


class RealStudioAdapters:
    def __init__(self, container: Container) -> None:
        self._container = container
        self._initial_settings = container.settings_provider.current()  # from config.toml
        self._holder = SettingsHolder()
        # From now on the engine follows the settings edited in Studio.
        container.settings_provider = self._holder

    @property
    def clock(self) -> SystemClock:
        return self._container.clock

    @property
    def ids(self) -> UuidFactory:
        return self._container.ids

    @cached_property
    def events(self) -> InMemoryEventBus:
        return InMemoryEventBus()

    @cached_property
    def database(self) -> Database:
        db = Database(self._container.data_dir / DB_FILE, self._container.clock)
        db.migrate()
        return db

    @cached_property
    def queries(self) -> SqliteStudioQueries:
        return SqliteStudioQueries(self.database)

    @cached_property
    def review_store(self) -> SqliteClipReviewStore:
        return SqliteClipReviewStore(self.database)

    @cached_property
    def job_repository(self) -> SqliteJobRepository:
        return SqliteJobRepository(self.database)

    @cached_property
    def job_log(self) -> SqliteJobLog:
        return SqliteJobLog(self.database)

    @property
    def clip_files(self) -> ClipFiles:
        return ClipFiles(self.database, self._container.data_dir)

    @property
    def disk_usage(self) -> DataFolderUsage:
        return DataFolderUsage(self._container.data_dir)

    @property
    def publication_store(self) -> SqliteStore:
        return self._container.store

    @property
    def publish_service(self) -> PublishService:
        self._container.account_names = self.account_repository.names  # the Accounts page decides
        return self._container.publish_service

    @cached_property
    def credentials(self) -> EnvironmentCredentialStore:
        return credential_store(self._container.data_dir)

    @property
    def secure_random(self) -> OsRandom:
        return OsRandom()

    @cached_property
    def account_repository(self) -> SqliteAccountRepository:
        return SqliteAccountRepository(self.database, self.clock)

    @cached_property
    def account_readiness(self) -> FsAccountReadiness:
        tokens = self._container.token_store
        profiles = self._container.data_dir / "browser-profiles"
        return FsAccountReadiness(profiles, lambda name: tokens.load(name) is not None)

    def initial_accounts(self) -> tuple[str, ...]:
        return tuple(self._container.config.publish.accounts)

    @property
    def live_board(self) -> LiveBoard:
        return self._container.live_board

    @cached_property
    def channel_repository(self) -> SqliteChannelRepository:
        return SqliteChannelRepository(self.database, self.clock)

    @cached_property
    def found_videos(self) -> SqliteFoundVideoStore:
        return SqliteFoundVideoStore(self.database)

    @cached_property
    def video_search(self) -> YtDlpVideoSearch:
        return YtDlpVideoSearch(self._container.watching.extract)

    @property
    def settings_holder(self) -> SettingsHolder:
        return self._holder

    @cached_property
    def settings_repository(self) -> SqliteSettingsRepository:
        return SqliteSettingsRepository(self.database, self.clock)

    @property
    def secrets(self) -> SecretService:
        return self._container.secrets

    def initial_settings(self) -> AppSettings:
        return self._initial_settings

    def settings_tools(self) -> SettingsTools:
        container = self._container
        previewer = FfmpegFramePreviewer(
            FfmpegRunner(timeout_s=PREVIEW_TIMEOUT_S),
            container.data_dir / "work" / "settings-preview",
            Path(container.config.render.fonts_dir) if container.config.render.fonts_dir else None,
        )
        deps = SettingsToolsDeps(
            self._holder,
            container.secrets,
            HttpLlmProbe(lambda host: UrllibHttpClient(BASE_ALLOWED_HOSTS | {host})),
            TelegramTestMessenger(container.http),
            previewer,
            self._latest_clip,
        )
        return SettingsTools(deps)

    def clip_thumbnails(self) -> ClipThumbnails:
        return ClipThumbnails(FfmpegRunner(timeout_s=THUMBNAIL_TIMEOUT_S))

    def _latest_clip(self) -> Path | None:
        for item in self.queries.clips(ClipFilter((), 10, "")):
            if item.has_media:
                return Path(self.queries.clip_media_path(item.id))
        return None

    def system_facts(self) -> tuple[tuple[str, str], ...]:
        c = self._container.config
        return (
            ("data_dir", str(self._container.data_dir.resolve())),
            ("log_level", c.app.log_level),
            ("tiktok_accounts", ", ".join(c.publish.accounts)),
            ("blocked_channel_ids", str(len(c.discovery.blocked_channel_ids))),
            ("fonts_dir", c.render.fonts_dir or "—"),
            ("hook_prompt_dir", c.hook.prompt_dir or "—"),
            ("separator_model", c.transcribe.separator_model),
            ("tiktok_browser_headless", str(c.tiktok_browser.headless).lower()),
        )

    def initial_watchlist(self) -> tuple[Channel, ...]:
        return self._container.watchlist

    def engine_runtime(self) -> ThreadedEngineRuntime:
        return ThreadedEngineRuntime(self._build_engine)

    def _build_engine(self) -> EngineParts:
        # The engine watches the channels followed in Studio, read live on every tick.
        self._container.watchlist_source = self.channel_repository
        self._container.channel_repository = self.channel_repository
        return engine_parts(self._container)

    def setup_parts(self) -> SetupParts:
        c = self._container
        state = SqliteAppStateStore(self.database, self.clock)
        env = RealEnvironment(
            self._holder, c.data_dir, c.config.render.fonts_dir or "", c.watching.extract, state
        )
        return real_setup_parts(env)

    def job_handlers(self) -> tuple[JobHandler, ...]:
        container = self._container
        scan = ScanVodJob(
            container.vod_scanner(None), SqliteScanLog(self.database), self.found_videos, self.clock
        )
        return (scan, RehookClipJob(container.pipeline))

    def job_scheduler(self) -> JobScheduler:
        return JobPools(workers=2)
