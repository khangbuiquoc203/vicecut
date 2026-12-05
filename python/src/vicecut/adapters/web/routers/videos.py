"""GTA VI videos found on YouTube (ADR 0008): list, search now, scan, dismiss."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.schemas import JobAccepted
from vicecut.adapters.web.video_dtos import FoundVideoOut, ScanFoundIn, found_video_out
from vicecut.domain.found_videos import FoundStatus

router = APIRouter(tags=["videos"])
Deps = Annotated[WebDeps, Depends(web_deps)]


@router.get("/videos/found")
def list_found_videos(
    deps: Deps, status: Literal["new", "dismissed", "sign_in_required"] = "new"
) -> list[FoundVideoOut]:
    now = deps.clock.now()
    wanted = FoundStatus(status)
    videos = (
        deps.videos.new_videos() if wanted is FoundStatus.NEW else deps.videos.set_aside(wanted)
    )
    return [found_video_out(video, now) for video in videos]


@router.post("/videos:search", status_code=202)
def search_videos(deps: Deps) -> JobAccepted:
    return JobAccepted.of(deps.job_requests.search())


@router.post("/videos/found/{video_id}:scan", status_code=202)
def scan_found_video(video_id: str, deps: Deps, body: ScanFoundIn | None = None) -> JobAccepted:
    return JobAccepted.of(deps.videos.scan(video_id, body.max_clips if body else None))


@router.post("/videos/found/{video_id}:restore", status_code=204)
def restore_found_video(video_id: str, deps: Deps) -> Response:
    deps.videos.restore(video_id)
    return Response(status_code=204)


@router.post("/videos/found/{video_id}:dismiss", status_code=204)
def dismiss_found_video(video_id: str, deps: Deps) -> Response:
    deps.videos.dismiss(video_id)
    return Response(status_code=204)
