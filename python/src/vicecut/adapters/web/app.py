"""``create_app``: the FastAPI driving adapter — REST + SSE under ``/api/v1`` and the built SPA
(with ``index.html`` fallback so client-side routes work on reload)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from vicecut.adapters.web.deps import WebDeps
from vicecut.adapters.web.errors import install_error_handlers
from vicecut.adapters.web.routers import (
    accounts,
    auth,
    channels,
    clips,
    health,
    jobs,
    live,
    secrets,
    settings,
    storage,
    studio,
    videos,
)
from vicecut.adapters.web.security import auth_guard

API_PREFIX = "/api/v1"
# The one inline <style> allowed is the scroll lock Radix dialogs add (react-remove-scroll-bar),
# pinned by its hash. If an upgrade changes its text the browser console reports the new hash and
# web/e2e/jobs.spec.ts (it fails on console errors) catches it.
_DIALOG_STYLE_HASH = "'sha256-nzTgYzXYDNe6BAHiiI7NNlfK8n/auuOAhh2t92YvuXo='"
_SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; media-src 'self'; "
        f"style-src 'self' {_DIALOG_STYLE_HASH}; "
        "script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}


def create_app(deps: WebDeps, spa_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="ViceCut API", version=deps.version, docs_url=f"{API_PREFIX}/docs")
    app.state.deps = deps
    install_error_handlers(app)
    routers = (
        studio,
        auth,
        clips,
        channels,
        accounts,
        live,
        health,
        settings,
        secrets,
        jobs,
        videos,
        storage,
    )
    for module in routers:
        app.include_router(module.router, prefix=API_PREFIX)
    app.middleware("http")(auth_guard(deps))
    app.middleware("http")(_security_headers)
    if spa_dir is not None and (spa_dir / "index.html").is_file():
        _mount_spa(app, spa_dir)
    return app


async def _security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    for name, value in _SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    return response


def _mount_spa(app: FastAPI, spa_dir: Path) -> None:
    app.mount("/assets", StaticFiles(directory=spa_dir / "assets"), name="assets")
    index = spa_dir / "index.html"

    @app.get("/{path:path}", include_in_schema=False, response_model=None)
    def spa(path: str) -> FileResponse | JSONResponse:
        if path.startswith("api/"):
            return JSONResponse({"title": "Not Found", "status": 404}, status_code=404)
        candidate = (spa_dir / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(spa_dir.resolve()):
            return FileResponse(candidate)
        return FileResponse(index)
