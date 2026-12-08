"""Composition of ViceCut Studio: use cases on top of an adapter factory (real or demo)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from fastapi import FastAPI

from vicecut.adapters.web.app import create_app
from vicecut.adapters.web.deps import WebDeps
from vicecut.application.use_cases.accounts import AccountService, AccountServiceDeps
from vicecut.application.use_cases.auth import AuthDeps, AuthService
from vicecut.application.use_cases.channels import ChannelService, ChannelServiceDeps
from vicecut.application.use_cases.clips import ClipReviewDeps, ClipReviewService
from vicecut.application.use_cases.engine import EngineController
from vicecut.application.use_cases.jobs import JobHandler, JobRegistry, JobRunner, JobRunnerDeps
from vicecut.application.use_cases.settings import SettingsService, SettingsServiceDeps
from vicecut.bootstrap.factories import StudioAdapters
from vicecut.bootstrap.periodic import PeriodicTask
from vicecut.bootstrap.spa import spa_directory
from vicecut.bootstrap.studio_publishing import build_publishing_parts
from vicecut.bootstrap.studio_setup import build_setup_services
from vicecut.bootstrap.studio_storage import build_storage_parts
from vicecut.bootstrap.studio_videos import SearchTimer, build_video_parts
from vicecut.domain.engine import EngineState
from vicecut.domain.errors import ConfigError

log = logging.getLogger(__name__)
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})
SPA_DIR = spa_directory()
DEFAULT_BIND = "127.0.0.1:8080"


@dataclass(frozen=True, slots=True)
class Studio:
    app: FastAPI
    engine: EngineController
    jobs: JobRunner
    auth: AuthService
    timer: SearchTimer
    publishing: PeriodicTask
    storage: PeriodicTask

    def shutdown(self) -> None:
        self.timer.stop()
        self.publishing.stop()
        self.storage.stop()
        if self.engine.status() is EngineState.RUNNING:
            self.engine.stop()
        self.jobs.shutdown()


def build_studio(
    adapters: StudioAdapters, demo: bool, spa_dir: Path = SPA_DIR, bind: str = DEFAULT_BIND
) -> Studio:
    settings = _settings(adapters)  # first: the engine parts below read the settings
    storage = build_storage_parts(adapters)
    videos = build_video_parts(adapters, storage.service)
    jobs, registry = _jobs(adapters, videos.job)
    videos.jobs.bind(jobs)
    if not demo:
        videos.timer.start()
    publishing = build_publishing_parts(adapters)
    publishing.timer.start()  # demo too: it posts to a dry-run folder
    storage.timer.start()
    setup = build_setup_services(adapters, registry)
    engine = EngineController(adapters.engine_runtime(), adapters.events)
    review = ClipReviewService(
        ClipReviewDeps(adapters.review_store, adapters.publish_service, adapters.events)
    )
    auth = AuthService(AuthDeps(adapters.credentials, adapters.secure_random, adapters.clock))
    facts = (("bind", bind), *adapters.system_facts())
    deps = WebDeps(
        engine=engine,
        jobs=jobs,
        job_registry=registry,
        job_repository=adapters.job_repository,
        job_log=adapters.job_log,
        queries=adapters.queries,
        review=review,
        channels=_channels(adapters),
        accounts=_accounts(adapters),
        auth=auth,
        health=setup.health,
        setup=setup.setup,
        advisor=setup.advisor,
        live_board=adapters.live_board,
        settings=settings,
        secrets=adapters.secrets,
        settings_tools=adapters.settings_tools(),
        system_facts=facts,
        events=adapters.events,
        clock=adapters.clock,
        version=_version(),
        demo=demo,
        videos=videos.service,
        job_requests=videos.requests,
        thumbnails=adapters.clip_thumbnails(),
        publications=publishing.actions,
        storage=storage.service,
    )
    app = create_app(deps, spa_dir)
    return Studio(app, engine, jobs, auth, videos.timer, publishing.timer, storage.timer)


def _settings(adapters: StudioAdapters) -> SettingsService:
    deps = SettingsServiceDeps(
        adapters.settings_repository,
        adapters.settings_holder,
        adapters.secrets,
        adapters.events,
        adapters.clock,
    )
    service = SettingsService(deps)
    if service.initialize(adapters.initial_settings()).imported:
        log.info("settings imported from config.toml into the database")
    return service


def _jobs(adapters: StudioAdapters, search: JobHandler) -> tuple[JobRunner, JobRegistry]:
    registry = JobRegistry((*adapters.job_handlers(), search))
    jobs = JobRunner(
        JobRunnerDeps(
            registry,
            adapters.job_repository,
            adapters.events,
            adapters.clock,
            adapters.ids,
            adapters.job_log,
        ),
        scheduler=adapters.job_scheduler(),
    )
    interrupted = jobs.recover()
    if interrupted:
        log.info("%d job(s) left unfinished by the last run marked as interrupted", interrupted)
    return jobs, registry


def _channels(adapters: StudioAdapters) -> ChannelService:
    channels = ChannelService(
        ChannelServiceDeps(adapters.channel_repository, adapters.clock, adapters.ids)
    )
    imported = channels.import_watchlist(adapters.initial_watchlist())
    if imported:
        log.info("imported %d channel(s) from the config watchlist", imported)
    return channels


def _accounts(adapters: StudioAdapters) -> AccountService:
    accounts = AccountService(
        AccountServiceDeps(
            adapters.account_repository, adapters.account_readiness, adapters.clock, adapters.ids
        )
    )
    imported = accounts.import_names(adapters.initial_accounts())
    if imported:
        log.info("imported %d TikTok account(s) from the config", imported)
    return accounts


def check_bind(host: str, password_protected: bool) -> None:
    """Listening beyond this machine needs a password (ADR 0005)."""
    if host not in LOOPBACK and not password_protected:
        raise ConfigError(
            f"refusing to listen on {host} without a password: run `vicecut set-password` "
            "(or set VICECUT_PASSWORD), or use 127.0.0.1."
        )


def _version() -> str:
    try:
        return version("vicecut")
    except PackageNotFoundError:  # pragma: no cover - running from a source tree
        return "0.0.0"
