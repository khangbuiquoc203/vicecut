"""System health, the setup wizard and model downloads."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.mappers import health_out, recommendation_out, setup_out
from vicecut.adapters.web.schemas import (
    HealthOut,
    JobAccepted,
    ModelIn,
    RecommendationOut,
    SetupOut,
    SetupStepIn,
)
from vicecut.application.use_cases.health import HEALTH_CHECK
from vicecut.application.use_cases.setup import DOWNLOAD_WHISPER, PULL_MODEL
from vicecut.domain.errors import DomainError
from vicecut.domain.setup import SetupStep

router = APIRouter()
Deps = Annotated[WebDeps, Depends(web_deps)]


@router.get("/health", tags=["health"])
def health(deps: Deps) -> HealthOut:
    return health_out(deps.health.latest())


@router.post("/health:run", tags=["health"], status_code=202)
def run_health(deps: Deps) -> JobAccepted:
    return JobAccepted(job_id=deps.jobs.submit(HEALTH_CHECK, {}).job.id)


@router.get("/setup", tags=["setup"])
def get_setup(deps: Deps) -> SetupOut:
    return setup_out(deps.setup.progress())


@router.put("/setup", tags=["setup"])
def move_setup(body: SetupStepIn, deps: Deps) -> SetupOut:
    try:
        step = SetupStep(body.step)
    except ValueError:
        raise DomainError(f"unknown setup step: {body.step!r}") from None
    return setup_out(deps.setup.move_to(step))


@router.post("/setup:complete", tags=["setup"])
def complete_setup(deps: Deps) -> SetupOut:
    return setup_out(deps.setup.complete())


@router.post("/setup:reopen", tags=["setup"])
def reopen_setup(deps: Deps) -> SetupOut:
    return setup_out(deps.setup.reopen())


@router.get("/setup/recommendation", tags=["setup"])
def recommendation(deps: Deps) -> RecommendationOut:
    return recommendation_out(deps.advisor.advise(), deps.advisor.installed_models())


@router.post("/models/ollama:pull", tags=["setup"], status_code=202)
def pull_model(body: ModelIn, deps: Deps) -> JobAccepted:
    model = body.model.strip() or deps.settings.get().ai.llm_model
    return JobAccepted(job_id=deps.jobs.submit(PULL_MODEL, {"model": model}).job.id)


@router.post("/models/whisper:download", tags=["setup"], status_code=202)
def download_whisper(body: ModelIn, deps: Deps) -> JobAccepted:
    return JobAccepted(
        job_id=deps.jobs.submit(DOWNLOAD_WHISPER, {"model": body.model.strip()}).job.id
    )
