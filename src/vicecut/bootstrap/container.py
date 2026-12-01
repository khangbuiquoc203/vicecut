"""The only place where adapters are instantiated and wired into use cases (with ``factories/``).

Everything is built lazily (``cached_property``) so a command only pays for what it uses:
``vicecut discover`` never loads Whisper, ``vicecut publish`` never touches yt-dlp.

User-tunable values come from ``settings_provider`` (ADR 0004): fixed settings read from
config.toml for the CLI, or the live snapshot Studio edits. Components that depend on them read
the current settings when they act, so Studio changes apply without rebuilding the container.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import cached_property
from pathlib import Path
from urllib.parse import urlparse

from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.loudness import YtDlpLoudness
from vicecut.adapters.secrets.fernet_vault import FernetSecretVault, OsEnvironment
from vicecut.adapters.storage.hook_context import JsonHookContextStore
from vicecut.adapters.storage.sqlite import SqliteStore
from vicecut.adapters.system import SystemClock, UuidFactory
from vicecut.adapters.tiktok.browser import PlaywrightTikTokPublisher
from vicecut.adapters.tiktok.official import TikTokAppSettings, TikTokOAuth, TokenStore
from vicecut.adapters.youtube.chat import ChatDownloaderLiveChat, YtDlpReplayChat
from vicecut.adapters.youtube.comments import YtDlpComments
from vicecut.adapters.youtube.footage import FootageRouter
from vicecut.adapters.youtube.inspector import YtDlpVideoInspector
from vicecut.adapters.youtube.recorder import RecorderSettings, SegmentRecorder
from vicecut.adapters.youtube.vod_footage import YtDlpVodFootage
from vicecut.application.detect import MomentDetector
from vicecut.application.live import (
    LiveSession,
    LiveStreamCollector,
    LiveSupervisor,
    SessionStarter,
)
from vicecut.application.live_board import LiveBoard
from vicecut.application.moment_plan import CompositeMomentSource
from vicecut.application.moment_sources import (
    ChatReplaySource,
    CommentTimestampSource,
    HeatmapSource,
    LoudnessSource,
)
from vicecut.application.ports import (
    ChannelRepository,
    HookWriter,
    Notifier,
    Publisher,
    SettingsProvider,
    WatchlistSource,
)
from vicecut.application.publish import PublishService
from vicecut.application.publish_router import UniformPublishers
from vicecut.application.rehook import RehookService
from vicecut.application.settings_runtime import StaticSettings
from vicecut.application.use_cases.secrets import SecretService
from vicecut.application.vod import VodScanner
from vicecut.bootstrap.config import Config
from vicecut.bootstrap.cuda_path import use_cuda_libraries
from vicecut.bootstrap.factories.live_parts import (
    SettingsDetection,
    SettingsNotifier,
    publish_settings,
)
from vicecut.bootstrap.factories.pipeline import BASE_ALLOWED_HOSTS, ClipPipeline, PipelineInfra
from vicecut.bootstrap.factories.publishing import PublishingInfra, PublishingParts
from vicecut.bootstrap.factories.recording import RecordingParts
from vicecut.bootstrap.factories.rendering import cut_encoders
from vicecut.bootstrap.factories.secret_env import secret_env_vars
from vicecut.bootstrap.factories.speech import SpeechInfra, speech_source
from vicecut.bootstrap.factories.watching import WatchingParts
from vicecut.bootstrap.ffmpeg_path import use_ffmpeg_dir
from vicecut.bootstrap.runtime import RunnerSettings
from vicecut.bootstrap.settings_import import settings_from_config
from vicecut.domain.models import Channel, MomentCandidate


class Container:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.data_dir = config.app.data_dir
        use_ffmpeg_dir(config.app.ffmpeg_dir)  # before any ffmpeg or yt-dlp is started
        use_cuda_libraries()  # before the speech model loads cuBLAS / cuDNN
        # Studio swaps these for its database (None = config.toml watchlist).
        self.watchlist_source: WatchlistSource | None = None
        self.channel_repository: ChannelRepository | None = None  # Studio: suggestions
        self.account_names: Callable[[], tuple[str, ...]] | None = None  # Studio: accounts page
        self.settings_provider: SettingsProvider = StaticSettings(settings_from_config(config))

    # --- infrastructure ---------------------------------------------------------------------

    @cached_property
    def clock(self) -> SystemClock:
        return SystemClock()

    @cached_property
    def ids(self) -> UuidFactory:
        return UuidFactory()

    @cached_property
    def http(self) -> UrllibHttpClient:
        llm_host = urlparse(self.config.judge.base_url).hostname or "localhost"
        return UrllibHttpClient(BASE_ALLOWED_HOSTS | {llm_host})

    @cached_property
    def store(self) -> SqliteStore:
        return SqliteStore(self.data_dir / "vicecut.db", self.clock)

    @cached_property
    def ffmpeg(self) -> FfmpegRunner:
        return FfmpegRunner()

    @cached_property
    def secrets(self) -> SecretService:
        env_vars = secret_env_vars(self.config)
        vault = FernetSecretVault(self.data_dir, self.clock)
        return SecretService(vault, OsEnvironment(), env_vars)

    @cached_property
    def notifier(self) -> Notifier:
        return SettingsNotifier(self.settings_provider, self.http, self.secrets)

    # --- detection, recording & production --------------------------------------------------

    @cached_property
    def detector(self) -> MomentDetector:
        return MomentDetector(SettingsDetection(self.settings_provider), self.ids)

    @cached_property
    def recording(self) -> RecordingParts:
        return RecordingParts(
            self.settings_provider, self.data_dir, self.ffmpeg, self.clock, self.watching.extract
        )

    @property
    def recorder_settings(self) -> RecorderSettings:
        return self.recording.settings

    @property
    def recorder(self) -> SegmentRecorder:
        return self.recording.recorder

    def restart_recorder(self) -> None:
        """Engine (re)start: the recording buffer takes the current live settings."""
        self.recording.restart()

    @cached_property
    def pipeline(self) -> ClipPipeline:
        c = self.config
        vod = YtDlpVodFootage(
            extra=self.watching.cookies.options,
            local_cut=(self.ffmpeg, cut_encoders(self.ffmpeg)),
        )
        footage = FootageRouter(self.recording.footage(), vod)
        infra = PipelineInfra(
            self.data_dir,
            self.ffmpeg,
            self.store,
            JsonHookContextStore(self.data_dir / "work"),
            footage,
            self.secrets,
            fonts_dir=c.render.fonts_dir,
            prompt_dir=c.hook.prompt_dir,
            separator_model=c.transcribe.separator_model,
            quality=vod,
        )
        return ClipPipeline(self.settings_provider, infra)

    @property
    def producer(self) -> ClipPipeline:
        return self.pipeline

    @property
    def rehook_service(self) -> RehookService:
        return self.pipeline.rehook_service()

    @property
    def hook_writer(self) -> HookWriter:
        return self.pipeline.hook_writer()

    # --- publishing (factories/publishing.py) -------------------------------------------------

    @cached_property
    def publishing(self) -> PublishingParts:
        return PublishingParts(
            PublishingInfra(self.config, self.data_dir, self.http, self.secrets, self.clock),
            self.settings_provider,
        )

    @property
    def browser_publisher(self) -> PlaywrightTikTokPublisher:
        return self.publishing.browser_publisher

    @property
    def tiktok_app(self) -> TikTokAppSettings:
        return self.publishing.tiktok_app

    @property
    def token_store(self) -> TokenStore:
        return self.publishing.token_store

    @property
    def tiktok_oauth(self) -> TikTokOAuth:
        return self.publishing.tiktok_oauth

    @property
    def publisher(self) -> Publisher:
        return self.publishing.publisher

    @cached_property
    def publish_service(self) -> PublishService:
        configured = tuple(self.config.publish.accounts)
        accounts = self.account_names or (lambda: configured)
        settings = publish_settings(self.settings_provider, accounts)
        publishers = UniformPublishers(self.publisher)
        return PublishService(publishers, self.store, settings, self.clock, self.ids, self.notifier)

    # --- YouTube discovery & orchestration --------------------------------------------------

    @cached_property
    def watchlist(self) -> tuple[Channel, ...]:
        return tuple(
            Channel(e.channel_id or e.handle, e.handle, e.name) for e in self.config.watchlist
        )

    def live_session(self, sink: Callable[[MomentCandidate], None]) -> LiveSession:
        chat = ChatDownloaderLiveChat()
        return LiveSession(chat, self.recorder, self.detector, sink, self.live_board)

    @cached_property
    def watching(self) -> WatchingParts:
        return WatchingParts(self)

    @property
    def collector(self) -> LiveStreamCollector:
        return self.watching.collector

    @property
    def live_board(self) -> LiveBoard:
        return self.watching.board

    def supervisor(self, start_session: SessionStarter) -> LiveSupervisor:
        return self.watching.supervisor(start_session)

    def runner_settings(self) -> RunnerSettings:
        s = self.settings_provider.current()
        return RunnerSettings(
            s.live.poll_interval_s, s.publishing.publish_interval_s, record_live=s.live.enabled
        )

    def vod_scanner(self, publisher: PublishService | None) -> VodScanner:
        cookies = self.watching.cookies.options
        planner = CompositeMomentSource(
            [
                HeatmapSource(),
                CommentTimestampSource(YtDlpComments(cookies)),
                ChatReplaySource(YtDlpReplayChat(), self.detector),
                LoudnessSource(YtDlpLoudness(self.ffmpeg, self.data_dir / "work", cookies)),
                speech_source(
                    SpeechInfra(
                        self.settings_provider, self.secrets, self.data_dir / "work", cookies
                    )
                ),
            ],
            self.settings_provider,
        )
        return VodScanner(
            YtDlpVideoInspector(self.watching.extract),
            planner,
            self.pipeline,
            self.ids,
            self.settings_provider,
            publisher,
        )

    def ensure_dirs(self) -> list[Path]:
        names = ("work", "clips", "recordings", "browser-profiles", "tokens", "dry-run")
        paths = [self.data_dir / name for name in names]
        for path in paths:
            path.mkdir(parents=True, exist_ok=True)
        return paths
