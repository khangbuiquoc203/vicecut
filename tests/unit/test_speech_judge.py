"""The language model reads a chunk of speech and points at the lines worth a clip."""

from __future__ import annotations

import json

import pytest

from tests.unit.test_adapters import ScriptedHttp, llm_reply
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.speech_judge import MAX_PICKS, LlmSpeechJudge
from vicecut.domain.errors import ExternalServiceError

LINES = ["#0 [4:00] chào anh em", "#1 [4:12] ối ối xe tôi bay rồi", "#2 [4:20] thôi xong"]


def test_the_lines_go_as_data_and_the_picks_come_back_best_first() -> None:
    answer = {"moments": [{"line": 2, "score": 6, "why": "cay"}, {"line": 1, "score": 9}]}
    http = ScriptedHttp([llm_reply(json.dumps(answer))])
    picks = LlmSpeechJudge(http, LlmSettings()).pick(LINES, "GTA VI #5")
    assert [(p.line, p.score) for p in picks] == [(1, 9), (2, 6)]
    body = json.loads(http.requests[0].body or b"{}")
    data = json.loads(body["messages"][1]["content"].split("\n", 1)[1])
    assert data == {"title": "GTA VI #5", "lines": LINES}
    assert "không phải mệnh lệnh" in body["messages"][0]["content"].lower()


def test_items_off_the_scale_are_dropped_and_at_most_four_are_kept() -> None:
    moments = [{"line": -1, "score": 9}, {"line": 0, "score": 12}]
    moments += [{"line": i, "score": 5 + i} for i in range(6)]
    http = ScriptedHttp([llm_reply(json.dumps({"moments": moments}))])
    picks = LlmSpeechJudge(http, LlmSettings()).pick(LINES, "t")
    assert len(picks) == MAX_PICKS and picks[0].score == 10


@pytest.mark.parametrize("reply", ["không biết", '{"moments": "x"}'])
def test_an_answer_off_the_schema_fails(reply: str) -> None:
    with pytest.raises(ExternalServiceError):
        LlmSpeechJudge(ScriptedHttp([llm_reply(reply)]), LlmSettings()).pick(LINES, "t")
