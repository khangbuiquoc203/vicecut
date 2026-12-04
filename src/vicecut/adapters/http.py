"""Minimal HTTP client on the standard library, with an outbound host allowlist.

Every adapter that talks HTTP (LLM, TikTok API, Telegram) goes through ``HttpClient`` so that
data coming from the outside (chat, LLM output) can never make us call an arbitrary host.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from http.client import HTTPMessage
from typing import IO, Any, Protocol
from urllib.parse import urlparse

from vicecut.domain.errors import ExternalServiceError

DEADLINE_FACTOR = 2.0  # total time allowed = this x the per-wait timeout


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status: int
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)

    def json(self) -> Any:
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ExternalServiceError(f"invalid JSON response: {self.body[:200]!r}") from exc


@dataclass(frozen=True, slots=True)
class HttpRequest:
    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None
    timeout_s: float = 60.0

    @staticmethod
    def json_post(
        url: str,
        payload: Any,
        headers: Mapping[str, str] | None = None,
        timeout_s: float = 60.0,
    ) -> HttpRequest:
        merged = {"Content-Type": "application/json; charset=UTF-8", **(headers or {})}
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return HttpRequest("POST", url, merged, body, timeout_s)


class HttpClient(Protocol):
    def send(self, request: HttpRequest) -> HttpResponse: ...


class StreamingHttpClient(Protocol):
    """A client that can also read a long response line by line (e.g. a model download)."""

    def stream_lines(self, request: HttpRequest) -> Iterator[str]: ...


class HostNotAllowedError(ExternalServiceError):
    """Raised when a request targets a host outside the allowlist."""


class _AllowlistRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to an allowed host: a redirect must not escape the allowlist."""

    def __init__(self, check_host: Callable[[str], None]) -> None:
        self._check_host = check_host

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        self._check_host(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class UrllibHttpClient:
    """``HttpClient`` on urllib. Hosts match exactly or as a suffix (``.tiktokapis.com``).

    Redirects are followed only to allowed hosts too."""

    def __init__(self, allowed_hosts: frozenset[str]) -> None:
        self._allowed = allowed_hosts
        self._opener = urllib.request.build_opener(_AllowlistRedirects(self._check_host))

    def send(self, request: HttpRequest) -> HttpResponse:
        """One request with a hard deadline of ``DEADLINE_FACTOR`` x ``timeout_s`` in all.

        ``timeout_s`` only limits each wait on the socket: a server that keeps the connection
        alive but never finishes (an LLM stuck generating) would block for ever, so the request
        runs in a helper thread and the caller stops waiting at the deadline."""
        self._check_host(request.url)
        outcome: list[HttpResponse | BaseException] = []

        def work() -> None:
            try:
                outcome.append(self._send_once(request))
            except BaseException as exc:  # handed to the caller below
                outcome.append(exc)

        worker = threading.Thread(target=work, name="http-request", daemon=True)
        worker.start()
        worker.join(request.timeout_s * DEADLINE_FACTOR)
        if not outcome:
            raise ExternalServiceError(
                f"request to {_where(request.url)} did not finish within "
                f"{request.timeout_s * DEADLINE_FACTOR:.0f} s"
            )
        result = outcome[0]
        if isinstance(result, BaseException):
            raise result
        return result

    def _send_once(self, request: HttpRequest) -> HttpResponse:
        raw = urllib.request.Request(  # noqa: S310 - scheme and host validated by the caller
            request.url, data=request.body, headers=dict(request.headers), method=request.method
        )
        try:
            with self._opener.open(raw, timeout=request.timeout_s) as resp:
                return HttpResponse(resp.status, resp.read(), dict(resp.headers.items()))
        except urllib.error.HTTPError as exc:
            body = exc.read()[:500]
            raise ExternalServiceError(
                f"HTTP {exc.code} from {_where(request.url)}: {body!r}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ExternalServiceError(f"request to {_where(request.url)} failed: {exc}") from exc

    def stream_lines(self, request: HttpRequest) -> Iterator[str]:
        """Yields the response body line by line; ``timeout_s`` applies to each read."""
        self._check_host(request.url)
        raw = urllib.request.Request(  # noqa: S310 - scheme and host validated above
            request.url, data=request.body, headers=dict(request.headers), method=request.method
        )
        try:
            with self._opener.open(raw, timeout=request.timeout_s) as resp:
                for line in resp:
                    text = line.decode("utf-8", errors="replace").strip()
                    if text:
                        yield text
        except urllib.error.HTTPError as exc:
            raise ExternalServiceError(f"HTTP {exc.code} from {_where(request.url)}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ExternalServiceError(f"request to {_where(request.url)} failed: {exc}") from exc

    def _check_host(self, url: str) -> None:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if parsed.scheme not in {"http", "https"} or not self._is_allowed(host):
            raise HostNotAllowedError(f"outbound host not allowed: {host or url}")

    def _is_allowed(self, host: str) -> bool:
        return any(
            host == allowed or (allowed.startswith(".") and host.endswith(allowed))
            for allowed in self._allowed
        )


def _where(url: str) -> str:
    """Scheme and host only: paths may carry secrets (Telegram puts the bot token there)."""
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.hostname or '?'}"
