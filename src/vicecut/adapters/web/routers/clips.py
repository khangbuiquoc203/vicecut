"""Clips, VOD scans and publications routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.mappers import clip_detail_out, clip_out, publication_out
from vicecut.adapters.web.schemas import (
    ClipCopyIn,
    ClipDetailOut,
    ClipPage,
    ClipStatusOut,
    JobAccepted,
    PublicationOut,
    PublicationStatusOut,
    ScanIn,
)
from vicecut.adapters.web.settings_schemas import CaptionPreviewOut
from vicecut.application.job_requests import ScanRequest
from vicecut.application.queries import ClipFilter
from vicecut.application.use_cases.clips import ClipCopyEdit
from vicecut.application.use_cases.job_handlers import REHOOK_CLIP
from vicecut.domain.errors import NotFoundError

router = APIRouter()
Deps = Annotated[WebDeps, Depends(web_deps)]
Statuses = Annotated[list[str] | None, Query(description="Filter by status (repeatable)")]


@router.get("/clips", tags=["clips"])
def list_clips(
    deps: Deps,
    status: Statuses = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str = "",
) -> ClipPage:
    items = deps.queries.clips(ClipFilter(tuple(status or ()), limit, cursor))
    next_cursor = items[-1].id if len(items) == limit else None
    return ClipPage(items=[clip_out(i) for i in items], next_cursor=next_cursor)


@router.get("/clips/{clip_id}", tags=["clips"])
def get_clip(clip_id: str, deps: Deps) -> ClipDetailOut:
    return clip_detail_out(deps.queries.clip(clip_id))


@router.patch("/clips/{clip_id}", tags=["clips"])
def edit_clip_copy(clip_id: str, body: ClipCopyIn, deps: Deps) -> ClipDetailOut:
    deps.review.edit_copy(clip_id, ClipCopyEdit(body.caption, tuple(body.hashtags)))
    return clip_detail_out(deps.queries.clip(clip_id))


@router.get("/clips/{clip_id}/versions/{n}/media", tags=["clips"], response_class=FileResponse)
def clip_media(clip_id: str, n: int, deps: Deps) -> FileResponse:
    if n != 1:
        raise NotFoundError(f"clip {clip_id} has no version {n}")
    return FileResponse(deps.queries.clip_media_path(clip_id), media_type="video/mp4")


@router.get("/clips/{clip_id}/versions/{n}/thumbnail", tags=["clips"], response_class=FileResponse)
def clip_thumbnail(clip_id: str, n: int, deps: Deps) -> FileResponse:
    """A small still of the clip (JPEG) for the clip grid."""
    if n != 1:
        raise NotFoundError(f"clip {clip_id} has no version {n}")
    video = deps.queries.clip_media_path(clip_id)
    return FileResponse(deps.thumbnails.of(video), media_type="image/jpeg")


@router.post("/clips/{clip_id}:approve", tags=["clips"])
def approve_clip(clip_id: str, deps: Deps) -> ClipStatusOut:
    return ClipStatusOut(id=clip_id, status=deps.review.approve(clip_id).value)


@router.post("/clips/{clip_id}:reject", tags=["clips"])
def reject_clip(clip_id: str, deps: Deps) -> ClipStatusOut:
    return ClipStatusOut(id=clip_id, status=deps.review.reject(clip_id).value)


@router.get("/clips/{clip_id}/post-preview", tags=["clips"])
def clip_post_preview(clip_id: str, deps: Deps) -> CaptionPreviewOut:
    return CaptionPreviewOut(caption=deps.review.post_preview(clip_id))


@router.post("/clips/{clip_id}:reopen", tags=["clips"])
def reopen_clip(clip_id: str, deps: Deps) -> ClipStatusOut:
    return ClipStatusOut(id=clip_id, status=deps.review.reopen(clip_id).value)


@router.post("/clips/{clip_id}:rehook", tags=["clips"], status_code=202)
def rehook_clip(clip_id: str, deps: Deps) -> JobAccepted:
    deps.queries.clip(clip_id)  # 404 before queueing a job for a clip that does not exist
    return JobAccepted(job_id=deps.jobs.submit(REHOOK_CLIP, {"clip_id": clip_id}).job.id)


@router.post("/scans", tags=["clips"], status_code=202)
def scan_vod(body: ScanIn, deps: Deps) -> JobAccepted:
    return JobAccepted.of(deps.job_requests.scan(ScanRequest(body.url, body.max_clips)))


@router.post("/publications/{publication_id}:retry", tags=["publications"])
def retry_publication(publication_id: str, deps: Deps) -> PublicationStatusOut:
    post = deps.publications.retry(publication_id)
    return PublicationStatusOut(id=post.id, status=post.status.value)


@router.post("/publications/{publication_id}:release", tags=["publications"])
def release_publication(publication_id: str, deps: Deps) -> PublicationStatusOut:
    post = deps.publications.release(publication_id)
    return PublicationStatusOut(id=post.id, status=post.status.value)


@router.get("/publications", tags=["publications"])
def list_publications(
    deps: Deps, status: Statuses = None, limit: Annotated[int, Query(ge=1, le=200)] = 100
) -> list[PublicationOut]:
    items = deps.queries.publications(tuple(status or ()), limit)
    return [publication_out(i) for i in items]
