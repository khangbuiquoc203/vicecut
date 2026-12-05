"""A server that accepts the connection but never answers must not block a job for hours."""

from __future__ import annotations

import socket
import threading
import time

import pytest

from vicecut.adapters.http import HttpRequest, UrllibHttpClient
from vicecut.adapters.llm.chat import LlmSettings, json_chat_request
from vicecut.domain.errors import ExternalServiceError


class SilentServer:
    """Accepts connections and sends a slow trickle of whitespace: every socket wait succeeds."""

    def __init__(self) -> None:
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(4)
        self.port = self.sock.getsockname()[1]
        self.stop = threading.Event()
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        self.sock.settimeout(0.2)
        while not self.stop.is_set():
            try:
                conn, _ = self.sock.accept()
            except OSError:
                continue
            threading.Thread(target=self._trickle, args=(conn,), daemon=True).start()

    def _trickle(self, conn: socket.socket) -> None:
        conn.recv(65536)
        conn.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n")
        while not self.stop.is_set():
            try:
                conn.sendall(b"1\r\n \r\n")
            except OSError:
                return
            time.sleep(0.2)


def test_a_response_that_never_finishes_is_given_up_at_the_deadline() -> None:
    server = SilentServer()
    try:
        client = UrllibHttpClient(frozenset({"127.0.0.1"}))
        request = HttpRequest("GET", f"http://127.0.0.1:{server.port}/", timeout_s=0.6)
        started = time.monotonic()
        with pytest.raises(ExternalServiceError, match="did not finish within"):
            client.send(request)
        assert time.monotonic() - started < 5  # about 1.2 s: twice the per-wait timeout
    finally:
        server.stop.set()


def test_llm_requests_cap_the_answer_length() -> None:
    request = json_chat_request(LlmSettings(max_tokens=300), "system", "user")
    assert b'"max_tokens": 300' in (request.body or b"")
    assert b'"max_tokens": 2048' in (json_chat_request(LlmSettings(), "s", "u").body or b"")
