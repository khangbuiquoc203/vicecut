"""Pulling an Ollama model with progress (``POST /api/pull`` streams one JSON object per line)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from vicecut.adapters.http import HttpRequest, StreamingHttpClient
from vicecut.application.ports.setup import ProgressCallback
from vicecut.domain.errors import ExternalServiceError

PULL_TIMEOUT_S = 3600.0  # large models take a while; each read still times out on silence


class OllamaPuller:
    """``http_for(host)``: an allowlisted client that may reach that host (the model server)."""

    def __init__(self, http_for: Callable[[str], StreamingHttpClient]) -> None:
        self._http_for = http_for

    def pull(self, base_url: str, model: str, on_progress: ProgressCallback) -> None:
        parsed = urlparse(base_url)
        http = self._http_for(parsed.hostname or "localhost")
        request = HttpRequest.json_post(
            f"{parsed.scheme}://{parsed.netloc}/api/pull",
            {"model": model, "stream": True},
            timeout_s=PULL_TIMEOUT_S,
        )
        layers: dict[str, tuple[int, int]] = {}
        for line in http.stream_lines(request):
            event = _event(line)
            if "error" in event:
                raise ExternalServiceError(f"Ollama could not pull {model}: {event['error']}")
            status = str(event.get("status", ""))
            if event.get("total"):
                layers[str(event.get("digest", status))] = (
                    int(event["total"]),
                    int(event.get("completed", 0)),
                )
            on_progress(_fraction(layers, status), status[:80] or "working")


def _event(line: str) -> dict[str, Any]:
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _fraction(layers: dict[str, tuple[int, int]], status: str) -> float:
    if status == "success":
        return 1.0
    total = sum(t for t, _ in layers.values())
    done = sum(c for _, c in layers.values())
    return min(done / total, 0.99) if total else 0.0
