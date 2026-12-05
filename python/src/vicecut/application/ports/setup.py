"""Ports for the setup wizard: remembered state, hardware, and model downloads."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from vicecut.domain.hardware import HardwareProfile


class AppStateStore(Protocol):
    """Small named values the app remembers across restarts (not user settings)."""

    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str) -> None: ...


class HardwareDetector(Protocol):
    def detect(self, ollama_available: bool) -> HardwareProfile: ...


class OllamaCatalog(Protocol):
    def installed(self, base_url: str) -> tuple[str, ...]:
        """Raises ``ExternalServiceError`` when the server is not reachable."""
        ...


ProgressCallback = Callable[[float, str], None]


class ModelPuller(Protocol):
    def pull(self, base_url: str, model: str, on_progress: ProgressCallback) -> None:
        """Downloads an Ollama model. Raises ``ExternalServiceError``."""
        ...


class WhisperDownloader(Protocol):
    def download(self, model: str) -> None:
        """Fetches a speech model into the local cache. Raises ``ExternalServiceError``."""
        ...
