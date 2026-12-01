"""Publishing through whichever mode is set now (dry run / browser / official API)."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path

from vicecut.application.ports import Publisher
from vicecut.domain.errors import ConfigError


class PublisherRouter:
    """A ``Publisher`` that picks the real one per post from the current mode; each publisher is
    built on first use (so dry-run never needs TikTok credentials or a browser)."""

    def __init__(
        self, mode: Callable[[], str], builders: Mapping[str, Callable[[], Publisher]]
    ) -> None:
        self._mode = mode
        self._builders = builders
        self._built: dict[str, Publisher] = {}
        self._lock = threading.Lock()

    def publish(self, account: str, video: Path, caption: str) -> str:
        return self.current().publish(account, video, caption)

    def current(self) -> Publisher:
        mode = self._mode()
        with self._lock:
            if mode not in self._built:
                if mode not in self._builders:
                    raise ConfigError(f"unknown publish mode: {mode}")
                self._built[mode] = self._builders[mode]()
            return self._built[mode]


class UniformPublishers(Mapping[str, Publisher]):
    """Every account posts through the same publisher, so accounts can come and go at runtime."""

    def __init__(self, publisher: Publisher) -> None:
        self._publisher = publisher

    def __getitem__(self, account: str) -> Publisher:
        return self._publisher

    def __contains__(self, account: object) -> bool:
        return True

    def __iter__(self) -> Iterator[str]:
        return iter(())

    def __len__(self) -> int:
        return 0
