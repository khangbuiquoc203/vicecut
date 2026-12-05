"""Optional YouTube cookies for yt-dlp: user-supplied, never logged, never returned by the API.

Off by default. A cookies file (Netscape format) or a browser name (``chrome``, ``firefox``,
``edge``) is stored as a secret; when present it is passed to yt-dlp so it acts as the user's own
session. That is the only way ViceCut deals with YouTube's "Sign in to confirm you're not a bot"
check: there is no bypass.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from vicecut.adapters.youtube.ytdlp import Extractor, Info, ytdlp_extract
from vicecut.application.use_cases.secrets import SecretService
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.settings_changes import SecretName


class SecretCookies:
    """Reads the cookie secrets on every call, so a change in Settings applies at once."""

    def __init__(self, secrets: SecretService) -> None:
        self._secrets = secrets

    def options(self) -> Mapping[str, Any]:
        cookie_file = self._secrets.value(SecretName.YOUTUBE_COOKIES_FILE)
        if cookie_file:
            if not Path(cookie_file).is_file():  # the path is a secret: it is not repeated here
                raise ExternalServiceError("the YouTube cookies file set in Settings was not found")
            return {"cookiefile": cookie_file}
        browser = self._secrets.value(SecretName.YOUTUBE_COOKIES_BROWSER)
        return {"cookiesfrombrowser": (browser,)} if browser else {}


class CookieExtractor:
    """``Extractor`` that adds the user's cookies (when set) to every yt-dlp call."""

    def __init__(self, cookies: SecretCookies, inner: Extractor = ytdlp_extract) -> None:
        self._cookies = cookies
        self._inner = inner

    def __call__(self, url: str, options: Mapping[str, Any]) -> Info:
        return self._inner(url, {**self._cookies.options(), **options})
