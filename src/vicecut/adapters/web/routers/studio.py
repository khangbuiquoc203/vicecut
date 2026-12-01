"""Engine, dashboard, system routes. Routes only parse → call a use case/query → map."""

from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.schemas import (
    DashboardOut,
    EngineOut,
    SourceQualityOut,
    SystemInfoOut,
    VersionOut,
)

router = APIRouter()
Deps = Annotated[WebDeps, Depends(web_deps)]


def _engine(deps: WebDeps) -> EngineOut:
    return EngineOut(state=deps.engine.status().value, detail=deps.engine.detail)


@router.get("/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/version", tags=["system"])
def version(deps: Deps) -> VersionOut:
    return VersionOut(version=deps.version)


@router.get("/system/info", tags=["system"])
def system_info(deps: Deps) -> SystemInfoOut:
    return SystemInfoOut(
        version=deps.version, demo=deps.demo, job_kinds=list(deps.job_registry.kinds)
    )


@router.get("/engine", tags=["engine"])
def engine_status(deps: Deps) -> EngineOut:
    return _engine(deps)


@router.post("/engine:start", tags=["engine"])
def engine_start(deps: Deps) -> EngineOut:
    deps.engine.start()
    return _engine(deps)


@router.post("/engine:stop", tags=["engine"])
def engine_stop(deps: Deps) -> EngineOut:
    deps.engine.stop()
    return _engine(deps)


@router.post("/engine:restart", tags=["engine"])
def engine_restart(deps: Deps) -> EngineOut:
    deps.engine.restart()
    return _engine(deps)


@router.get("/stats/moment-sources", tags=["dashboard"])
def moment_source_quality(deps: Deps) -> list[SourceQualityOut]:
    """Per signal source: regions proposed, passed by the AI, approved and rejected by you."""
    return [SourceQualityOut(**asdict(row)) for row in deps.queries.moment_source_quality()]


@router.get("/dashboard/summary", tags=["dashboard"])
def dashboard(deps: Deps) -> DashboardOut:
    summary = deps.queries.dashboard(deps.clock.now() - timedelta(hours=24))
    return DashboardOut(
        moments_24h=summary.moments_24h,
        clips_total=summary.clips_total,
        pending_review=summary.pending_review,
        scheduled=summary.scheduled,
        published=summary.published,
        failed_publications=summary.failed_publications,
        rejected=summary.rejected,
        engine=_engine(deps),
    )
