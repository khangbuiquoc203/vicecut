"""Sign in / out, session state and the Studio password."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from vicecut.adapters.web.deps import WebDeps, web_deps
from vicecut.adapters.web.schemas import AuthSessionOut, LoginIn, PasswordIn
from vicecut.adapters.web.security import (
    SESSION_COOKIE,
    clear_session_cookies,
    set_session_cookies,
)

router = APIRouter(tags=["auth"])
Deps = Annotated[WebDeps, Depends(web_deps)]
UNKNOWN_CLIENT = "unknown"


@router.get("/auth/session")
def auth_session(request: Request, deps: Deps) -> AuthSessionOut:
    state = deps.auth.state(request.cookies.get(SESSION_COOKIE))
    return AuthSessionOut(enabled=state.enabled, authenticated=state.authenticated)


@router.post("/auth/login", status_code=204)
def login(body: LoginIn, request: Request, deps: Deps) -> Response:
    client = request.client.host if request.client else UNKNOWN_CLIENT
    ticket = deps.auth.login(client, body.password)
    response = Response(status_code=204)
    set_session_cookies(request, response, ticket)
    return response


@router.post("/auth/logout", status_code=204)
def logout(request: Request, deps: Deps) -> Response:
    deps.auth.logout(request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    clear_session_cookies(response)
    return response


@router.put("/auth/password", status_code=204)
def set_password(body: PasswordIn, deps: Deps) -> Response:
    deps.auth.set_password(body.current_password, body.new_password)
    response = Response(status_code=204)
    clear_session_cookies(response)
    return response
