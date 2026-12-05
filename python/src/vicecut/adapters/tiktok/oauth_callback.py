"""Captures the OAuth ``code`` on a local redirect URI (or from a pasted redirect URL)."""

from __future__ import annotations

import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from vicecut.domain.errors import PublishError

_DONE_PAGE = "Đã kết nối TikTok với ViceCut. Bạn có thể đóng tab này.".encode()


def code_from_redirect_url(url: str, expected_state: str) -> str:
    """Extract and verify ``code``/``state`` from the URL TikTok redirected to."""
    query = parse_qs(urlparse(url).query)
    if query.get("state", [""])[0] != expected_state:
        raise PublishError("OAuth state mismatch (possible CSRF); start again")
    code = query.get("code", [""])[0]
    if not code:
        raise PublishError(f"no code in redirect: {query.get('error_description', query)}")
    return code


def wait_for_code(redirect_uri: str, expected_state: str, timeout_s: float = 300) -> str:
    """Serve the redirect URI on localhost once and return the verified authorization code."""
    target = urlparse(redirect_uri)
    received: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if urlparse(self.path).path != target.path:
                self.send_error(404)
                return
            try:
                received.append(code_from_redirect_url(self.path, expected_state))
            except PublishError as exc:
                self.send_error(400, str(exc))
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(_DONE_PAGE)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    with HTTPServer((target.hostname or "127.0.0.1", target.port or 80), Handler) as server:
        server.timeout = 1
        deadline = time.monotonic() + timeout_s
        while not received and time.monotonic() < deadline:
            server.handle_request()
    if not received:
        raise PublishError("timed out waiting for TikTok authorization")
    return received[0]
