"""Engine parts that read the current settings at the moment they act (ADR 0004)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import timedelta

from vicecut.adapters.http import UrllibHttpClient
from vicecut.adapters.notify import NullNotifier, TelegramNotifier
from vicecut.adapters.youtube.ytdlp import DiscoverySettings, Extractor, YtDlpLiveDiscovery
from vicecut.application.ports import Notifier, SettingsProvider
from vicecut.application.publish import PublishSettings
from vicecut.application.settings_runtime import Rebuilt
from vicecut.application.use_cases.secrets import SecretService
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.cadence import CadencePolicy
from vicecut.domain.models import LiveStream
from vicecut.domain.post_text import CaptionConfig
from vicecut.domain.scoring import ScoringConfig
from vicecut.domain.settings_changes import SecretName
from vicecut.domain.spike import SpikeConfig


@dataclass(frozen=True, slots=True)
class SettingsDetection:
    """Spike knobs: read when a live session starts. Scoring: read for every candidate."""

    provider: SettingsProvider

    def spike(self) -> SpikeConfig:
        return self.provider.current().detection.spike_config()

    def scoring(self) -> ScoringConfig:
        return self.provider.current().detection.scoring_config()


class SettingsDiscovery:
    """Discovery with the current queries and limits on every tick (off = finds nothing)."""

    def __init__(self, provider: SettingsProvider, extract: Extractor) -> None:
        self._provider = provider
        self._bound = Rebuilt(provider, lambda s: s.discovery, lambda s: _discovery(s, extract))

    def discover(self) -> Sequence[LiveStream]:
        if not self._provider.current().discovery.enabled:
            return ()
        return self._bound.get().discover()


def _discovery(s: AppSettings, extract: Extractor) -> YtDlpLiveDiscovery:
    d = s.discovery
    settings = DiscoverySettings(
        d.queries, d.min_viewers, d.max_results_per_query, d.require_vietnamese
    )
    return YtDlpLiveDiscovery(settings, extract)


class SettingsNotifier:
    """Telegram when switched on (chat id from settings, bot token from the vault/env)."""

    def __init__(
        self, provider: SettingsProvider, http: UrllibHttpClient, secrets: SecretService
    ) -> None:
        self._secrets = secrets
        self._http = http
        self._bound = Rebuilt(provider, self._key, self._build)

    def notify(self, text: str) -> None:
        self._bound.get().notify(text)

    def _key(self, s: AppSettings) -> tuple[object, ...]:
        token = self._secrets.value(SecretName.TELEGRAM_BOT_TOKEN)
        n = s.notifications
        return (n.telegram_enabled, n.telegram_chat_id, hash(token))

    def _build(self, s: AppSettings) -> Notifier:
        n = s.notifications
        token = self._secrets.value(SecretName.TELEGRAM_BOT_TOKEN)
        if not (n.telegram_enabled and token and n.telegram_chat_id):
            return NullNotifier()
        return TelegramNotifier(self._http, token, n.telegram_chat_id)


def publish_settings(
    provider: SettingsProvider, accounts: Callable[[], tuple[str, ...]]
) -> Callable[[], PublishSettings]:
    """Accounts are read on every call (the Accounts page); the rest comes from the settings."""

    def current() -> PublishSettings:
        p = provider.current().publishing
        return PublishSettings(
            accounts=accounts(),
            caption=CaptionConfig(p.caption_template, p.base_hashtags),
            cadence=CadencePolicy(p.max_per_day, timedelta(minutes=p.min_spacing_min)),
            hold_auto_discovered=p.hold_auto_discovered,
            paused=p.paused,
        )

    return current
