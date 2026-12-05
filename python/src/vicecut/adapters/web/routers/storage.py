"""The data folder's size against the storage limit, and a cleanup on request."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.storage_dtos import CleanupOut, StorageOut

router = APIRouter(tags=["storage"])
Deps = Annotated[WebDeps, Depends(web_deps)]


@router.get("/storage")
def storage_status(deps: Deps) -> StorageOut:
    return StorageOut.of(deps.storage.status())


@router.post("/storage:clean")
def clean_storage(deps: Deps) -> CleanupOut:
    return CleanupOut.of(deps.storage.clean())
