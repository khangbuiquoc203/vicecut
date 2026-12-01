"""Use cases: run the system health checks (Composite) and remember the latest report."""

from __future__ import annotations

import logging
import threading
from collections.abc import Sequence

from vicecut.application.ports import Clock, JobParams
from vicecut.application.ports.health import HealthCheck
from vicecut.application.use_cases.jobs import CancelToken, ProgressReporter
from vicecut.domain.health import CheckResult, HealthReport, Severity
from vicecut.domain.progress import StagePlan

log = logging.getLogger(__name__)
HEALTH_CHECK = "health_check"


class HealthRegistry:
    """Runs every registered check; one crashing check becomes a failed result, not an outage."""

    def __init__(self, checks: Sequence[HealthCheck]) -> None:
        ids = [c.check_id for c in checks]
        if len(set(ids)) != len(ids):
            raise ValueError(f"duplicate health check ids: {ids}")
        self._checks = tuple(checks)

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(c.check_id for c in self._checks)

    def run_one(self, check: HealthCheck) -> CheckResult:
        try:
            return check.run()
        except Exception as exc:  # a broken check must not hide the others
            log.warning("health check %s crashed: %s", check.check_id, exc)
            return CheckResult(
                check.check_id,
                check.check_id.replace("_", " ").capitalize(),
                Severity.WARNING,
                passed=False,
                detail=f"the check itself failed: {exc}",
            )

    @property
    def checks(self) -> tuple[HealthCheck, ...]:
        return self._checks


class HealthService:
    def __init__(self, registry: HealthRegistry, clock: Clock) -> None:
        self._registry = registry
        self._clock = clock
        self._lock = threading.Lock()
        self._last: HealthReport | None = None

    def latest(self) -> HealthReport | None:
        with self._lock:
            return self._last

    def run(self, progress: ProgressReporter | None = None) -> HealthReport:
        results: list[CheckResult] = []
        checks = self._registry.checks
        for index, check in enumerate(checks):
            if progress is not None:
                progress(index / max(len(checks), 1), f"Checking {check.check_id}")
            results.append(self._registry.run_one(check))
        report = HealthReport(self._clock.now(), tuple(results))
        with self._lock:
            self._last = report
        return report


class HealthCheckJob:
    """Job: ``POST /health:run`` returns at once; the checks (some talk to the network) run here."""

    kind = HEALTH_CHECK
    stages: tuple[StagePlan, ...] = (StagePlan("checks"),)

    def __init__(self, service: HealthService) -> None:
        self._service = service

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        report = self._service.run(progress)
        problems = sum(
            1 for r in report.results if not r.passed and r.severity is not Severity.INFO
        )
        return "all checks passed" if problems == 0 else f"{problems} thing(s) need attention"
