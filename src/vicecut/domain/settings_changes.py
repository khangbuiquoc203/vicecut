"""What a settings save changes (and how soon it applies), and which secrets settings need."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import DomainError
from vicecut.domain.settings_codec import JsonValue, to_document
from vicecut.domain.settings_fields import SCHEMA
from vicecut.domain.settings_schema import ApplyLevel
from vicecut.domain.settings_validation import SettingError


@dataclass(frozen=True, slots=True)
class SettingChange:
    path: str
    old: JsonValue
    new: JsonValue
    apply: ApplyLevel


def diff(old: AppSettings, new: AppSettings) -> tuple[SettingChange, ...]:
    before, after = to_document(old), to_document(new)
    return tuple(
        SettingChange(spec.path, a, b, spec.apply)
        for spec in SCHEMA
        if (a := before[spec.section][spec.name]) != (b := after[spec.section][spec.name])
    )


def highest_apply(changes: Iterable[SettingChange]) -> ApplyLevel | None:
    """``None`` when nothing changed."""
    return max((change.apply for change in changes), default=None)


class SecretName(StrEnum):
    TELEGRAM_BOT_TOKEN = "telegram_bot_token"  # noqa: S105 - a name, not a value
    TIKTOK_CLIENT_KEY = "tiktok_client_key"
    TIKTOK_CLIENT_SECRET = "tiktok_client_secret"  # noqa: S105 - a name, not a value
    LLM_API_KEY = "llm_api_key"
    YOUTUBE_COOKIES_FILE = "youtube_cookies_file"  # path to the user's own cookies.txt
    YOUTUBE_COOKIES_BROWSER = "youtube_cookies_browser"  # chrome | firefox | edge


COOKIE_BROWSERS = ("chrome", "firefox", "edge")


def normalise_secret(name: SecretName, value: str) -> str:
    """Trim a secret and check the shape of the ones that have one."""
    cleaned = value.strip()
    if name is SecretName.YOUTUBE_COOKIES_BROWSER:
        cleaned = cleaned.lower()
        if cleaned not in COOKIE_BROWSERS:
            raise DomainError(f"the browser must be one of: {', '.join(COOKIE_BROWSERS)}")
    return cleaned


def missing_secret_errors(
    settings: AppSettings, available: frozenset[SecretName]
) -> list[SettingError]:
    """Official TikTok posting needs the app's key and secret; Telegram needs its bot token."""
    needed: list[tuple[str, SecretName]] = []
    if settings.publishing.mode == "official":
        needed += [("publishing.mode", SecretName.TIKTOK_CLIENT_KEY)]
        needed += [("publishing.mode", SecretName.TIKTOK_CLIENT_SECRET)]
    if settings.notifications.telegram_enabled:
        needed += [("notifications.telegram_enabled", SecretName.TELEGRAM_BOT_TOKEN)]
    return [
        SettingError(path, "missing_secret", f"needs the secret {name.value} (set it below)")
        for path, name in needed
        if name not in available
    ]
