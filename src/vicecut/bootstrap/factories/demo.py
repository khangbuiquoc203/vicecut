"""Demo adapters (``vicecut serve --demo``): a throwaway database seeded with sample clips, an
engine that does nothing and jobs that only pretend. Never touches YouTube, Ollama or TikTok —
used for UI work, Storybook, E2E and screenshots."""

from __future__ import annotations

import tempfile
from datetime import datetime
from functools import cached_property
from pathlib import Path

from vicecut.adapters.auth.credentials import MemoryCredentialStore, OsRandom
from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.adapters.media.ffmpeg import FfmpegRunner
from vicecut.adapters.media.preview import FfmpegFramePreviewer
from vicecut.adapters.media.thumbnails import ClipThumbnails
from vicecut.adapters.notify import NullNotifier
from vicecut.adapters.secrets.fernet_vault import FernetSecretVault
from vicecut.adapters.storage.data_folder import ClipFiles, DataFolderUsage
from vicecut.adapters.storage.sqlite import Database, SqliteStore
from vicecut.adapters.storage.sqlite.account_store import SqliteAccountRepository
from vicecut.adapters.storage.sqlite.app_state_store import SqliteAppStateStore
from vicecut.adapters.storage.sqlite.channel_store import SqliteChannelRepository
from vicecut.adapters.storage.sqlite.found_video_store import SqliteFoundVideoStore
from vicecut.adapters.storage.sqlite.settings_store import SqliteSettingsRepository
from vicecut.adapters.storage.sqlite.studio_queries import SqliteStudioQueries
from vicecut.adapters.storage.sqlite.studio_store import (
    SqliteClipReviewStore,
    SqliteJobLog,
    SqliteJobRepository,
)
from vicecut.adapters.system import SystemClock, UuidFactory
from vicecut.adapters.tiktok.dry_run import DryRunPublisher
from vicecut.application.live_board import LiveBoard
from vicecut.application.ports import LlmProbeResult
from vicecut.application.publish import PublishService
from vicecut.application.publish_router import UniformPublishers
from vicecut.application.settings_runtime import SettingsHolder
from vicecut.application.use_cases.job_handlers import REHOOK_CLIP, SCAN_VOD
from vicecut.application.use_cases.jobs import JobHandler
from vicecut.application.use_cases.secrets import SecretService
from vicecut.application.use_cases.settings_tools import SettingsTools, SettingsToolsDeps
from vicecut.bootstrap.engine_runtime import IdleEngineRuntime
from vicecut.bootstrap.factories.demo_jobs import DemoRehookJob, DemoScanJob
from vicecut.bootstrap.factories.demo_media import make_demo_clip
from vicecut.bootstrap.factories.demo_setup import DemoWorld, demo_setup_parts
from vicecut.bootstrap.factories.demo_videos import DemoVideoSearch, seed_found_videos
from vicecut.bootstrap.factories.live_parts import publish_settings
from vicecut.bootstrap.factories.setup_parts import SetupParts
from vicecut.domain.accounts import AccountMethod, AccountStatus
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.channels import ChannelStatus, FollowedChannel
from vicecut.domain.models import (
    Channel,
    LayoutKind,
    LiveStream,
    MomentCandidate,
    RenderedClip,
    TimeWindow,
    Verdict,
)

# Invented streamers and moments (no real person or channel).
_SAMPLES = (
    ("Mèo Lười Gaming", '"Ủa xe tôi đâu rồi"', 8, "Xe bay lên trời giữa phố =)))"),
    ("Tí Tởn TV", "POV: 10 năm lái xe chưa đâm ai", 7, "Nói một đằng làm một nẻo 🤣"),
    ("Bé Dâu Chơi Game", '"Tôi bấm nhầm nút nhảy anh em ạ"', 9, "Pha tự sát để đời"),
    ("Anh Ba Gaming", '"Người yêu tôi là cái bàn phím"', 6, "FA lâu năm tâm sự"),
    ("Mèo Lười Gaming", "Khi donate 50 đồng mà streamer cảm động", 7, "Tình cảm vô giá 😭"),
    ("Tí Tởn TV", '"Tui hông sợ đâu mà"', 8, "Game kinh dị lúc nửa đêm"),
)
_STEP_S = 0.6
_LIVE_NOW = (
    ("Mèo Lười Gaming", "Hôm nay leo rank, ai vào xem đi", 2400),
    ("Cô Ba Review", "Hỏi đáp cùng chị Ba", 860),
)
_SUGGESTED = (
    ("Sóc Nâu Plays", "Live with 1,250 viewers: Đêm khuya chơi game kinh dị"),
    ("Chú Tư Bình Luận", "Live with 640 viewers: Bình luận trận chung kết"),
)


class DemoStudioAdapters:
    def __init__(
        self,
        data_dir: Path | None = None,
        step_s: float = _STEP_S,
        first_run: bool = False,
        with_media: bool = False,
    ) -> None:
        self._dir = data_dir or Path(tempfile.mkdtemp(prefix="vicecut-demo-"))
        self._step_s = step_s
        self._first_run = first_run
        self._with_media = with_media  # placeholder videos for the clips (needs ffmpeg)
        self._world = DemoWorld(step_s=step_s)
        self._holder = SettingsHolder()

    @cached_property
    def clock(self) -> SystemClock:
        return SystemClock()

    @cached_property
    def ids(self) -> UuidFactory:
        return UuidFactory()

    @cached_property
    def events(self) -> InMemoryEventBus:
        return InMemoryEventBus()

    @cached_property
    def store(self) -> SqliteStore:
        store = SqliteStore(self._dir / "demo.db", self.clock)
        _seed(store, self._dir / "clips" if self._with_media else None)
        return store

    @cached_property
    def database(self) -> Database:
        _ = self.store  # migrated and seeded first
        db = Database(self._dir / "demo.db", self.clock)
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
        return ClipFiles(self.database, self._dir)

    @property
    def disk_usage(self) -> DataFolderUsage:
        return DataFolderUsage(self._dir)

    @property
    def publication_store(self) -> SqliteStore:
        return self.store

    @cached_property
    def publish_service(self) -> PublishService:
        settings = publish_settings(self._holder, self.account_repository.names)
        publishers = UniformPublishers(DryRunPublisher(self._dir / "dry-run"))
        return PublishService(
            publishers, self.store, settings, self.clock, self.ids, NullNotifier()
        )

    @property
    def settings_holder(self) -> SettingsHolder:
        return self._holder

    @cached_property
    def settings_repository(self) -> SqliteSettingsRepository:
        return SqliteSettingsRepository(self.database, self.clock)

    @cached_property
    def secrets(self) -> SecretService:
        return SecretService(FernetSecretVault(self._dir, self.clock), _NoEnvironment(), {})

    def initial_settings(self) -> AppSettings:
        return AppSettings()

    def settings_tools(self) -> SettingsTools:
        previewer = FfmpegFramePreviewer(FfmpegRunner(timeout_s=30), self._dir / "preview", None)
        deps = SettingsToolsDeps(
            self._holder, self.secrets, _DemoProbe(), _DemoMessenger(), previewer, lambda: None
        )
        return SettingsTools(deps)

    def clip_thumbnails(self) -> ClipThumbnails:
        return ClipThumbnails(FfmpegRunner(timeout_s=30))

    def system_facts(self) -> tuple[tuple[str, str], ...]:
        return (("data_dir", str(self._dir)), ("log_level", "INFO"), ("tiktok_accounts", "main"))

    @cached_property
    def channel_repository(self) -> SqliteChannelRepository:
        repository = SqliteChannelRepository(self.database, self.clock)
        _seed_channels(repository, self.clock.now(), self.ids)
        return repository

    @cached_property
    def found_videos(self) -> SqliteFoundVideoStore:
        store = SqliteFoundVideoStore(self.database)
        seed_found_videos(store, self.clock.now())
        return store

    @cached_property
    def video_search(self) -> DemoVideoSearch:
        return DemoVideoSearch(self.clock.now())

    @cached_property
    def credentials(self) -> MemoryCredentialStore:
        return MemoryCredentialStore()

    @property
    def secure_random(self) -> OsRandom:
        return OsRandom()

    @cached_property
    def account_repository(self) -> SqliteAccountRepository:
        return SqliteAccountRepository(self.database, self.clock)

    @property
    def account_readiness(self) -> _DemoReadiness:
        return _DemoReadiness()

    def initial_accounts(self) -> tuple[str, ...]:
        return ("main",)

    @cached_property
    def live_board(self) -> LiveBoard:
        board = LiveBoard(self.clock)
        for i, (name, title, viewers) in enumerate(_LIVE_NOW):
            channel = Channel(f"UClive{i}", f"@live{i}", name, auto_discovered=i > 0)
            board.started(LiveStream(f"live{i}", channel, title, True, viewers))
        board.moment_detected("live0")
        for i in range(len(_LIVE_NOW)):
            board.buffer_measured(f"live{i}", (4 - i) * 310_000_000)
            for _ in range(int(240 / (i + 1))):
                board.chat_message(f"live{i}")
        return board

    def initial_watchlist(self) -> tuple[Channel, ...]:
        return ()  # the demo channels are seeded with the repository

    def setup_parts(self) -> SetupParts:
        state = SqliteAppStateStore(self.database, self.clock)
        return demo_setup_parts(state, self._world, self._first_run)

    def engine_runtime(self) -> IdleEngineRuntime:
        return IdleEngineRuntime()

    def job_handlers(self) -> tuple[JobHandler, ...]:
        return (
            DemoScanJob(SCAN_VOD, self._step_s),
            DemoRehookJob(REHOOK_CLIP, self._step_s),
        )


class _DemoReadiness:
    """Only the sample account counts as signed in; nothing touches a browser profile."""

    def status(self, name: str, method: AccountMethod) -> AccountStatus:
        return AccountStatus.CONNECTED if name == "main" else AccountStatus.NEEDS_LOGIN


class _DemoProbe:
    def probe(self, base_url: str, model: str, api_key: str, timeout_s: float) -> LlmProbeResult:
        return LlmProbeResult(420, "OK", ("qwen2.5:7b-instruct", "gemma3:12b"))


class _DemoMessenger:
    def send(self, bot_token: str, chat_id: str, text: str) -> None:
        """Demo: nothing is sent."""


class _NoEnvironment:
    """Demo mode never reads real credentials from the environment."""

    def get(self, name: str) -> str:
        return ""


def _seed_channels(repository: SqliteChannelRepository, now: datetime, ids: UuidFactory) -> None:
    followed = dict.fromkeys(name for name, *_ in _SAMPLES)  # unique, in order
    for i, name in enumerate(followed):
        channel = Channel(f"UCdemo{i}", f"@demo{i}", name)
        repository.save(FollowedChannel(ids.new_id(), channel, ChannelStatus.FOLLOWING, now))
    for i, (name, note) in enumerate(_SUGGESTED):
        channel = Channel(f"UCsuggest{i}", f"@suggest{i}", name, auto_discovered=True)
        status = ChannelStatus.SUGGESTED
        repository.save(FollowedChannel(ids.new_id(), channel, status, now, note=note))


def _seed(store: SqliteStore, clips_dir: Path | None) -> None:
    """``clips_dir``: where to write placeholder videos (None = clips without a video file)."""
    for i, (channel, hook, score, caption) in enumerate(_SAMPLES):
        stream = LiveStream(
            f"demo{i}", Channel(f"UCdemo{i}", f"@demo{i}", channel), "Demo live", False
        )
        moment = MomentCandidate(
            f"demo-clip-{i + 1}", stream, TimeWindow(60.0 * i, 60.0 * i + 45), 0.6 + i * 0.05
        )
        store.save_moment(moment)
        video = (clips_dir or Path()) / f"demo-clip-{i + 1}.mp4"
        if clips_dir is not None:
            make_demo_clip(video, i)
        clip = RenderedClip(moment.id, video, 45.0, LayoutKind.BLUR_BACKGROUND)
        verdict = Verdict(score, hook, caption, ("#demo", "#gaming"), "funny", "Sample data")
        store.save_clip(clip, verdict)
