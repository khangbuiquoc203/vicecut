"""Ports for system health checks."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from vicecut.domain.health import CheckResult, Platform


class HealthCheck(Protocol):
    """One thing to verify. ``run`` returns a failed result when unhealthy; it does not raise."""

    check_id: str

    def run(self) -> CheckResult: ...


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class CommandRunner(Protocol):
    def run(self, args: Sequence[str], timeout_s: float) -> CommandResult:
        """Raises ``ExternalServiceError`` when the program is missing or times out."""
        ...


class PlatformDetector(Protocol):
    def platform(self) -> Platform: ...
