"""Integration events: what the engine, jobs and use cases tell the
outside world. The web adapter turns them into Server-Sent Events."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from vicecut.domain.errors import DomainError

EVENT_NAMES = frozenset(
    {
        "engine.state_changed",
        "session.started",
        "session.ended",
        "session.chat_rate",
        "moment.detected",
        "clip.rendered",
        "clip.status_changed",
        "publication.status_changed",
        "account.status_changed",
        "job.created",
        "job.progress",
        "job.finished",
        "job.log",
        "health.changed",
        "settings.changed",
        "log.line",
    }
)

# Flat values; ``job.progress`` also carries one nested snapshot (plain JSON data).
Payload = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class IntegrationEvent:
    name: str
    payload: Payload = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.name not in EVENT_NAMES:
            raise DomainError(f"unknown event: {self.name}")
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))


def engine_state_changed(state: str, detail: str = "") -> IntegrationEvent:
    return IntegrationEvent("engine.state_changed", {"state": state, "detail": detail})


def clip_status_changed(clip_id: str, status: str) -> IntegrationEvent:
    return IntegrationEvent("clip.status_changed", {"clip_id": clip_id, "status": status})


def publication_status_changed(publication_id: str, status: str) -> IntegrationEvent:
    return IntegrationEvent(
        "publication.status_changed", {"publication_id": publication_id, "status": status}
    )


def settings_changed(version: int, paths: tuple[str, ...], apply_level: str) -> IntegrationEvent:
    """Paths and the highest apply level only: never values (a template may be long)."""
    payload: Payload = {"version": version, "paths": ",".join(paths), "apply_level": apply_level}
    return IntegrationEvent("settings.changed", payload)
