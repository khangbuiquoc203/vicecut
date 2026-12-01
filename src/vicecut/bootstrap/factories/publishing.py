"""TikTok publishers (dry run / browser / official API) and their credentials."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.system import SystemClock
from vicecut.adapters.tiktok.browser import (
    BrowserSelectors,
    BrowserSettings,
    PlaywrightTikTokPublisher,
)
from vicecut.adapters.tiktok.dry_run import DryRunPublisher
from vicecut.adapters.tiktok.official import (
    TikTokAppSettings,
    TikTokOAuth,
    TikTokOfficialPublisher,
    TokenStore,
)
from vicecut.application.ports import Publisher, SettingsProvider
from vicecut.application.publish_router import PublisherRouter
from vicecut.application.use_cases.secrets import SecretService
from vicecut.bootstrap.config import Config
from vicecut.domain.errors import ConfigError
from vicecut.domain.settings_changes import SecretName


@dataclass(frozen=True, slots=True)
class PublishingInfra:
    config: Config
    data_dir: Path
    http: UrllibHttpClient
    secrets: SecretService
    clock: SystemClock


class PublishingParts:
    def __init__(self, infra: PublishingInfra, provider: SettingsProvider) -> None:
        self._infra = infra
        self._provider = provider

    @cached_property
    def browser_publisher(self) -> PlaywrightTikTokPublisher:
        cfg = self._infra.config.tiktok_browser
        settings = BrowserSettings(
            profiles_dir=self._infra.data_dir / "browser-profiles",
            headless=cfg.headless,
            locale=cfg.locale,
            upload_timeout_s=cfg.upload_timeout_s,
            post_timeout_s=cfg.post_timeout_s,
            selectors=BrowserSelectors(**cfg.selectors),
        )
        return PlaywrightTikTokPublisher(settings)

    @cached_property
    def tiktok_app(self) -> TikTokAppSettings:
        cfg = self._infra.config.tiktok_official
        return TikTokAppSettings(
            client_key=self._required_secret(SecretName.TIKTOK_CLIENT_KEY),
            client_secret=self._required_secret(SecretName.TIKTOK_CLIENT_SECRET),
            redirect_uri=cfg.redirect_uri,
            post_mode=cfg.post_mode,
            privacy_level=cfg.privacy_level,
        )

    def _required_secret(self, name: SecretName) -> str:
        value = self._infra.secrets.value(name)
        if not value:
            raise ConfigError(f"{name.value} is not set (Settings > Publishing, or the env var)")
        return value

    @cached_property
    def token_store(self) -> TokenStore:
        return TokenStore(self._infra.data_dir / "tokens")

    @cached_property
    def tiktok_oauth(self) -> TikTokOAuth:
        return TikTokOAuth(self._infra.http, self.tiktok_app, self._infra.clock)

    @cached_property
    def publisher(self) -> Publisher:
        """Picks dry run / browser / official API per post from the current settings."""
        infra = self._infra
        builders: dict[str, Callable[[], Publisher]] = {
            "dry_run": lambda: DryRunPublisher(infra.data_dir / "dry-run"),
            "browser": lambda: self.browser_publisher,
            "official": lambda: TikTokOfficialPublisher(
                infra.http, self.tiktok_oauth, self.token_store, self.tiktok_app, infra.clock
            ),
        }
        return PublisherRouter(lambda: self._provider.current().publishing.mode, builders)
