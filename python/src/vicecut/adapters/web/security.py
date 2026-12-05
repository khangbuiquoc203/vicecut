"""Auth guard for the API (sign-in cookie + CSRF header) and the cookies themselves."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from vicecut.adapters.web.deps import WebDeps
from vicecut.adapters.web.errors import guard_problem
from vicecut.application.use_cases.auth import SESSION_IDLE, SessionTicket
from vicecut.domain.errors import ViceCutError

API_PREFIX = "/api/v1"
SESSION_COOKIE = "vc_session"
CSRF_COOKIE = "vc_csrf"
CSRF_HEADER = "X-CSRF-Token"
PUBLIC_PATHS = frozenset(
    {f"{API_PREFIX}/healthz", f"{API_PREFIX}/auth/login", f"{API_PREFIX}/auth/session"}
)
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def auth_guard(
    deps: WebDeps,
) -> Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]:
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        if path.startswith(f"{API_PREFIX}/") and path not in PUBLIC_PATHS:
            try:
                deps.auth.authorize(
                    request.cookies.get(SESSION_COOKIE),
                    request.headers.get(CSRF_HEADER),
                    mutating=request.method not in SAFE_METHODS,
                )
            except ViceCutError as exc:
                return guard_problem(exc, f"{request.method} {path}")
        return await call_next(request)

    return guard


def set_session_cookies(request: Request, response: Response, ticket: SessionTicket) -> None:
    secure = request.url.scheme == "https"
    max_age = int(SESSION_IDLE.total_seconds())
    # The session id is unreachable from scripts; the CSRF token must be readable by the SPA.
    response.set_cookie(
        SESSION_COOKIE,
        ticket.token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE,
        ticket.csrf,
        max_age=max_age,
        httponly=False,
        secure=secure,
        samesite="strict",
        path="/",
    )


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
