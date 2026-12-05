"""Shared plumbing for OpenAI-compatible chat completions (Ollama, vLLM, paid APIs)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Annotated, Any

from pydantic import BeforeValidator

from vicecut.adapters.http import HttpRequest
from vicecut.domain.errors import ExternalServiceError

_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)
_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")


@dataclass(frozen=True, slots=True)
class LlmSettings:
    base_url: str = "http://localhost:11434/v1"
    model: str = "qwen2.5:7b-instruct"
    api_key: str = ""
    timeout_s: float = 120.0
    temperature: float = 0.4
    max_transcript_chars: int = 8_000  # clips are <= 90 s: send the whole transcript
    max_tokens: int = 2_048  # a runaway generation must end (one ran for 3 hours without this)


def json_chat_request(settings: LlmSettings, system: str, user: str) -> HttpRequest:
    """A chat completion that asks for a single JSON object."""
    body = {
        "model": settings.model,
        "temperature": settings.temperature,
        "response_format": {"type": "json_object"},
        "max_tokens": settings.max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    headers = {"Authorization": f"Bearer {settings.api_key}"} if settings.api_key else {}
    url = settings.base_url.rstrip("/") + "/chat/completions"
    return HttpRequest.json_post(url, body, headers, settings.timeout_s)


def message_content(data: Any) -> str:
    try:
        return str(data["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError) as exc:
        raise ExternalServiceError(f"unexpected LLM response shape: {str(data)[:200]}") from exc


def json_object(content: str) -> str:
    """The JSON object inside a reply (tolerating prose or code fences around it)."""
    match = _JSON_OBJECT.search(content)
    if match is None:
        raise ExternalServiceError(f"LLM returned no JSON: {content[:200]!r}")
    return match.group(0)


def clamp_score(value: object) -> float:
    """Models answer 8, 8.5, "8" or "8/10": take the first number and clamp it to 0..10."""
    match = _NUMBER.search(str(value))
    number = float(match.group().replace(",", ".")) if match else 0.0
    return min(max(number, 0.0), 10.0)


Score = Annotated[float, BeforeValidator(clamp_score)]
