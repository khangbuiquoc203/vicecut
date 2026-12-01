"""Settings > AI > Test connection: one tiny chat request + Ollama's installed models."""

from __future__ import annotations

import time
from collections.abc import Callable
from urllib.parse import urlparse

from vicecut.adapters.http import HttpClient, HttpRequest
from vicecut.adapters.llm.chat import message_content
from vicecut.application.ports import LlmProbeResult
from vicecut.domain.errors import ExternalServiceError

_PROMPT = "Trả lời đúng một từ: OK"  # the model answers in the audience's language


class HttpLlmProbe:
    """``http_for(host)``: an allowlisted client that may reach that host (the configured LLM)."""

    def __init__(
        self,
        http_for: Callable[[str], HttpClient],
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http_for = http_for
        self._monotonic = monotonic

    def probe(self, base_url: str, model: str, api_key: str, timeout_s: float) -> LlmProbeResult:
        http = self._http_for(urlparse(base_url).hostname or "localhost")
        installed = self._ollama_models(http, base_url)
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": _PROMPT}],
            "max_tokens": 8,
        }
        request = HttpRequest.json_post(
            f"{base_url.rstrip('/')}/chat/completions",
            payload,
            headers=headers,
            timeout_s=timeout_s,
        )
        started = self._monotonic()
        response = http.send(request)
        latency = int((self._monotonic() - started) * 1000)
        if response.status >= 400:
            raise ExternalServiceError(f"the model server answered HTTP {response.status}")
        return LlmProbeResult(latency, message_content(response.json())[:200], installed)

    def _ollama_models(self, http: HttpClient, base_url: str) -> tuple[str, ...]:
        parsed = urlparse(base_url)
        tags = f"{parsed.scheme}://{parsed.netloc}/api/tags"
        try:
            data = http.send(HttpRequest("GET", tags, timeout_s=5)).json()
        except ExternalServiceError:
            return ()  # not Ollama (or unreachable: the chat request reports that)
        models = data.get("models", []) if isinstance(data, dict) else []
        return tuple(str(m.get("name", "")) for m in models if isinstance(m, dict))
