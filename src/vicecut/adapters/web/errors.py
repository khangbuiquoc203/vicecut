"""Domain/application errors → RFC 9457 ``application/problem+json`` responses."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from vicecut.domain.errors import (
    AuthenticationError,
    CsrfError,
    DomainError,
    ExternalServiceError,
    InvalidTransitionError,
    NotFoundError,
    RateLimitedError,
    VersionConflictError,
    ViceCutError,
)
from vicecut.domain.settings_validation import InvalidSettingsError

log = logging.getLogger(__name__)
PROBLEM_JSON = "application/problem+json"


class PreconditionRequiredError(ViceCutError):
    """A versioned update came without ``If-Match`` (RFC 6585: 428)."""


# Most specific first: the first matching class decides the HTTP status.
_STATUS: tuple[tuple[type[ViceCutError], int, str], ...] = (
    (PreconditionRequiredError, 428, "precondition_required"),
    (AuthenticationError, 401, "unauthenticated"),
    (CsrfError, 403, "csrf"),
    (RateLimitedError, 429, "rate_limited"),
    (NotFoundError, 404, "not_found"),
    (InvalidTransitionError, 409, "invalid_transition"),
    (VersionConflictError, 412, "version_conflict"),
    (DomainError, 422, "invalid_request"),
    (ExternalServiceError, 502, "external_service"),
    (ViceCutError, 500, "internal"),
)
# An unexpected error's message was written for the log, not for the browser: it can carry paths or
# a library's raw text. The details stay in the server log (and the Jobs page for a failed job).
INTERNAL_DETAIL = "Something went wrong on the server. The details are in its log."


def problem(
    status: int, title: str, detail: str, code: str, errors: list[dict[str, str]] | None = None
) -> JSONResponse:
    body: dict[str, object] = {
        "type": "about:blank", "title": title, "status": status, "detail": detail, "code": code,
    }  # fmt: skip
    if errors:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON)


def _field_errors(exc: Exception) -> list[dict[str, str]] | None:
    if not isinstance(exc, InvalidSettingsError):
        return None
    return [{"path": e.path, "code": e.code, "message": e.message} for e in exc.errors]


def _status_of(exc: ViceCutError) -> tuple[int, str]:
    for kind, status, code in _STATUS:
        if isinstance(exc, kind):
            return status, code
    raise exc  # pragma: no cover - _STATUS ends with ViceCutError


def _with_retry(response: JSONResponse, exc: ViceCutError) -> JSONResponse:
    if isinstance(exc, RateLimitedError):
        response.headers["Retry-After"] = str(exc.retry_after_s)
    return response


def problem_for(exc: ViceCutError, where: str = "") -> JSONResponse:
    """The RFC 9457 response for an error raised while serving a signed-in request."""
    status, code = _status_of(exc)
    if status >= 500:
        log.warning("%s failed: %s", where, exc)
    detail = INTERNAL_DETAIL if code == "internal" else str(exc)
    return _with_retry(problem(status, type(exc).__name__, detail, code, _field_errors(exc)), exc)


# Before sign-in nobody is known yet, so the answer is fixed text per kind of failure: nothing of
# the error's own message (which is written for the log) reaches an anonymous caller.
_GUARD_TEXT = {
    "unauthenticated": ("Unauthenticated", "Sign in to continue."),
    "csrf": ("Forbidden", "The request is missing its security token. Reload the page."),
    "rate_limited": ("Too many attempts", "Too many attempts. Wait a little and try again."),
}


def guard_problem(exc: ViceCutError, where: str = "") -> JSONResponse:
    """The RFC 9457 response of the auth guard, for a request that is not signed in yet."""
    status, code = _status_of(exc)
    log.log(logging.WARNING if status >= 500 else logging.DEBUG, "%s refused: %s", where, exc)
    title, detail = _GUARD_TEXT.get(code, ("Server error", INTERNAL_DETAIL))
    return _with_retry(problem(status, title, detail, code), exc)


def install_error_handlers(app: FastAPI) -> None:
    async def handle(request: Request, exc: Exception) -> JSONResponse:
        if not isinstance(exc, ViceCutError):  # pragma: no cover - only ViceCutError is registered
            raise exc
        return problem_for(exc, f"{request.method} {request.url.path}")

    app.add_exception_handler(ViceCutError, handle)
