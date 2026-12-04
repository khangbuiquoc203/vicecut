"""A redirect must not take a request to a host outside the allowlist."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from vicecut.adapters.http import HostNotAllowedError, HttpRequest, UrllibHttpClient

ALLOWED = frozenset({"127.0.0.1"})


class Server:
    """Answers ``/go?to=<url>`` with a 302 to that URL and anything else with 200 ``ok``."""

    def __init__(self) -> None:
        self.hits: list[str] = []
        hits = self.hits

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                hits.append(self.path)
                if self.path.startswith("/go?to="):
                    self.send_response(302)
                    self.send_header("Location", self.path.removeprefix("/go?to="))
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok\n")

            def log_message(self, *_: object) -> None:
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()


@pytest.fixture
def server() -> Iterator[Server]:
    running = Server()
    yield running
    running.httpd.shutdown()


def redirect(server: Server, to: str) -> HttpRequest:
    return HttpRequest("GET", f"http://127.0.0.1:{server.port}/go?to={to}", timeout_s=5)


def test_a_redirect_to_a_host_outside_the_allowlist_is_refused(server: Server) -> None:
    outside = f"http://localhost:{server.port}/secret"  # the same server under a name not allowed
    with pytest.raises(HostNotAllowedError, match="localhost"):
        UrllibHttpClient(ALLOWED).send(redirect(server, outside))
    assert "/secret" not in server.hits


def test_a_streamed_redirect_to_a_host_outside_the_allowlist_is_refused(server: Server) -> None:
    outside = f"http://localhost:{server.port}/secret"
    with pytest.raises(HostNotAllowedError, match="localhost"):
        list(UrllibHttpClient(ALLOWED).stream_lines(redirect(server, outside)))
    assert "/secret" not in server.hits


def test_a_redirect_inside_the_allowlist_is_followed(server: Server) -> None:
    inside = f"http://127.0.0.1:{server.port}/fine"
    assert UrllibHttpClient(ALLOWED).send(redirect(server, inside)).body == b"ok\n"
    assert list(UrllibHttpClient(ALLOWED).stream_lines(redirect(server, inside))) == ["ok"]
