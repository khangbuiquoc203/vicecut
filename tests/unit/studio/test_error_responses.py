import json

import pytest

from vicecut.adapters.web.errors import guard_problem, problem_for
from vicecut.domain.errors import (
    AuthenticationError,
    CsrfError,
    ExternalServiceError,
    NotFoundError,
    RateLimitedError,
    ViceCutError,
)


def body(exc: ViceCutError) -> dict[str, object]:
    response = problem_for(exc, "GET /api/v1/x")
    return dict(json.loads(bytes(response.body)))


def test_an_unexpected_error_keeps_its_details_in_the_log(caplog: pytest.LogCaptureFixture) -> None:
    exc = ViceCutError("cannot open D:\\data\\vicecut.sqlite3: database is locked")
    answer = body(exc)
    assert answer["status"] == 500
    assert answer["code"] == "internal"
    assert "sqlite3" not in str(answer)
    assert "sqlite3" in caplog.text


def test_an_external_service_error_tells_which_service_failed() -> None:
    answer = body(ExternalServiceError("ffmpeg was not found"))
    assert answer["status"] == 502
    assert answer["detail"] == "ffmpeg was not found"


def test_a_client_error_is_explained() -> None:
    answer = body(NotFoundError("no clip c1"))
    assert answer["status"] == 404
    assert answer["detail"] == "no clip c1"


def guard_body(exc: ViceCutError) -> dict[str, object]:
    response = guard_problem(exc, "GET /api/v1/x")
    return dict(json.loads(bytes(response.body)))


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (AuthenticationError("session 9f2c expired"), 401, "unauthenticated"),
        (CsrfError("token 9f2c does not match"), 403, "csrf"),
        (ExternalServiceError("cannot read 9f2c.json"), 502, "external_service"),
    ],
)
def test_before_sign_in_the_answer_is_fixed_text(exc: ViceCutError, status: int, code: str) -> None:
    answer = guard_body(exc)
    assert (answer["status"], answer["code"]) == (status, code)
    assert "9f2c" not in str(answer)
    assert answer["detail"]


def test_before_sign_in_a_rate_limit_still_says_when_to_retry() -> None:
    response = guard_problem(RateLimitedError(30), "POST /api/v1/x")
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "30"
