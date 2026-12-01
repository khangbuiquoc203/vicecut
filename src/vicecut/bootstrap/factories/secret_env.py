"""Which environment variable can supply each secret (the environment wins over the vault)."""

from __future__ import annotations

from vicecut.bootstrap.config import Config
from vicecut.domain.settings_changes import SecretName

YOUTUBE_COOKIES_FILE_ENV = "VICECUT_YOUTUBE_COOKIES_FILE"
YOUTUBE_COOKIES_BROWSER_ENV = "VICECUT_YOUTUBE_COOKIES_BROWSER"


def secret_env_vars(c: Config) -> dict[SecretName, str]:
    return {
        SecretName.TELEGRAM_BOT_TOKEN: c.telegram.bot_token_env,
        SecretName.TIKTOK_CLIENT_KEY: c.tiktok_official.client_key_env,
        SecretName.TIKTOK_CLIENT_SECRET: c.tiktok_official.client_secret_env,
        SecretName.LLM_API_KEY: c.judge.api_key_env,
        SecretName.YOUTUBE_COOKIES_FILE: YOUTUBE_COOKIES_FILE_ENV,
        SecretName.YOUTUBE_COOKIES_BROWSER: YOUTUBE_COOKIES_BROWSER_ENV,
    }
