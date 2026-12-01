"""System health: what a check reports, how bad a failure is, and how to fix it per platform."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from vicecut.domain.errors import DomainError


class Severity(StrEnum):
    """How much a *failing* check matters."""

    BLOCKER = "blocker"  # ViceCut cannot work until this is fixed
    WARNING = "warning"  # works, but worse or at risk
    INFO = "info"  # worth knowing


class HealthState(StrEnum):
    """What the UI shows. A passing check is always ``OK``."""

    OK = "ok"
    INFO = "info"
    WARNING = "warning"
    BLOCKER = "blocker"


class Platform(StrEnum):
    WINDOWS = "windows"
    MACOS = "macos"
    LINUX = "linux"
    DOCKER = "docker"


@dataclass(frozen=True, slots=True)
class FixHints:
    """The same fix worded for each platform; ``general`` covers the ones left blank."""

    general: str
    windows: str = ""
    macos: str = ""
    linux: str = ""
    docker: str = ""

    def for_platform(self, platform: Platform) -> str:
        return getattr(self, platform.value) or self.general


@dataclass(frozen=True, slots=True)
class CheckResult:
    check_id: str
    title: str
    severity: Severity
    passed: bool
    detail: str
    fix_hint: str = ""

    def __post_init__(self) -> None:
        if not self.check_id.strip() or not self.title.strip():
            raise DomainError("a health result needs an id and a title")

    @property
    def state(self) -> HealthState:
        return HealthState.OK if self.passed else HealthState(self.severity.value)


@dataclass(frozen=True, slots=True)
class HealthReport:
    checked_at: datetime
    results: tuple[CheckResult, ...]

    @property
    def overall(self) -> HealthState:
        return overall_state(self.results)

    @property
    def can_start(self) -> bool:
        """False while any blocker is open."""
        return self.overall is not HealthState.BLOCKER


def overall_state(results: Iterable[CheckResult]) -> HealthState:
    states = {r.state for r in results}
    for state in (HealthState.BLOCKER, HealthState.WARNING, HealthState.INFO):
        if state in states:
            return state
    return HealthState.OK
