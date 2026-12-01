"""Jobs routes and the Server-Sent Events stream."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.mappers import job_log_out, job_out
from vicecut.adapters.web.schemas import JobLogLineOut, JobOut
from vicecut.adapters.web.sse import event_stream

router = APIRouter()
Deps = Annotated[WebDeps, Depends(web_deps)]


@router.get("/jobs", tags=["jobs"])
def list_jobs(deps: Deps, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> list[JobOut]:
    return [job_out(r) for r in deps.job_repository.list_recent(limit)]


@router.get("/jobs/{job_id}", tags=["jobs"])
def get_job(job_id: str, deps: Deps) -> JobOut:
    return job_out(deps.job_repository.get(job_id))


@router.get("/jobs/{job_id}/events", tags=["jobs"])
def job_events(job_id: str, deps: Deps) -> list[JobLogLineOut]:
    """The job's short log, oldest line first (the newest 200 are kept)."""
    deps.job_repository.get(job_id)  # 404 for an unknown job
    return [job_log_out(line) for line in deps.job_log.lines(job_id)]


@router.post("/jobs/{job_id}:cancel", tags=["jobs"], status_code=202)
def cancel_job(job_id: str, deps: Deps) -> JobOut:
    deps.jobs.cancel(job_id)
    return job_out(deps.job_repository.get(job_id))


@router.get("/events", tags=["events"], response_class=StreamingResponse)
def events(
    request: Request,
    deps: Deps,
    last_event_id: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    """SSE: ``id: <seq>`` / ``event: <name>`` / ``data: {"ts", "payload"}``."""
    since = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0
    return StreamingResponse(
        event_stream(request, deps.events, deps.clock, since),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
