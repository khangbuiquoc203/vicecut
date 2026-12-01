"""What the engine is recording right now."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.mappers import session_out
from vicecut.adapters.web.schemas import SessionOut

router = APIRouter(tags=["live"])
Deps = Annotated[WebDeps, Depends(web_deps)]


@router.get("/sessions")
def list_sessions(deps: Deps) -> list[SessionOut]:
    return [session_out(s) for s in deps.live_board.snapshot()]
