"""Notifiers: Telegram (owner chat only) and a null object."""

from __future__ import annotations

import logging

from vicecut.adapters.http import HttpClient, HttpRequest
from vicecut.domain.errors import ExternalServiceError

log = logging.getLogger(__name__)


class NullNotifier:
    def notify(self, text: str) -> None:
        log.info("notify: %s", text)


class TelegramNotifier:
    """Notifications must never break the pipeline, so failures are logged and swallowed."""

    def __init__(self, http: HttpClient, bot_token: str, chat_id: str) -> None:
        self._http = http
        self._url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        self._chat_id = chat_id

    def notify(self, text: str) -> None:
        payload = {"chat_id": self._chat_id, "text": text[:4000], "disable_web_page_preview": True}
        try:
            self._http.send(HttpRequest.json_post(self._url, payload, timeout_s=15))
        except ExternalServiceError as exc:
            log.warning("telegram notify failed: %s", exc)


class TelegramTestMessenger:
    """Settings > Notifications > Send test message: unlike the notifier, failures are raised
    (with Telegram's description, never the URL that holds the token)."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def send(self, bot_token: str, chat_id: str, text: str) -> None:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        response = self._http.send(
            HttpRequest.json_post(url, {"chat_id": chat_id, "text": text}, timeout_s=15)
        )
        if response.status >= 400:
            raise ExternalServiceError(f"Telegram refused the message (HTTP {response.status})")
