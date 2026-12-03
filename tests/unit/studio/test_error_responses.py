import json

import pytest

from vicecut.adapters.web.errors import problem_for
from vicecut.domain.errors import ExternalServiceError, NotFoundError, ViceCutError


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
