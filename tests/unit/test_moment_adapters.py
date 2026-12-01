"""Adapters of the moment sources: yt-dlp metadata, comments, loudness output, the AI trimmer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.fakes import make_stream
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.trimmer import (
    OpenAICompatibleTrimmer,
    parse_trim_payload,
    transcript_lines,
)
from vicecut.adapters.media.loudness import SILENCE_DB, parse_levels
from vicecut.adapters.youtube.comments import batch_from_info
from vicecut.adapters.youtube.inspector import (
    YtDlpVideoInspector,
    heat_points,
    metadata_from_info,
)
from vicecut.adapters.youtube.login import HINT, needs_login, translated
from vicecut.application.ports.moments import TrimRequest
from vicecut.domain.clip_trim import TrimLimits
from vicecut.domain.errors import ExternalServiceError, LoginRequiredError
from vicecut.domain.models import Transcript, Word

FIXTURE = Path(__file__).parents[1] / "fixtures" / "heatmap_regular_100.json"


def info(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "abc",
        "title": "T",
        "channel": "C",
        "channel_id": "UC1",
        "uploader_id": "@c",
        "duration": 6009,
        "live_status": "was_live",
    }
    return base | over


class TestInspector:
    def test_a_finished_live_has_chat_and_no_heatmap(self) -> None:
        meta = metadata_from_info(info(chapters=[{"title": "a"}, {"title": "b"}]))
        assert meta.was_live and meta.heatmap == () and meta.chapters == 2
        assert meta.duration_s == 6009 and meta.stream.video_id == "abc"

    def test_a_premiere_with_a_chat_replay_has_chat_too(self) -> None:
        """Measured: a premiere reports ``not_live`` but offers its chat replay as ``live_chat``."""
        premiere = info(live_status="not_live", subtitles={"live_chat": [{"ext": "json"}]})
        assert metadata_from_info(premiere).was_live
        assert not metadata_from_info(info(live_status="not_live", subtitles={"en": []})).was_live

    def test_the_real_heatmap_is_read_and_clamped(self) -> None:
        raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
        data = info(duration=258, live_status="not_live", heatmap=raw["heatmap"])
        meta = metadata_from_info(data)
        assert len(meta.heatmap) == 100 and not meta.was_live
        assert all(0 <= p.value <= 1 and p.end_s > p.start_s for p in meta.heatmap)

    @pytest.mark.parametrize(
        "raw",
        [
            None,
            "nope",
            [1, 2],
            [{"start_time": 0}],
            [{"start_time": 5, "end_time": 1, "value": 1}],
            [{"start_time": "a", "end_time": 2, "value": 1}],
        ],
    )
    def test_missing_or_broken_heatmaps_mean_no_data_not_an_error(self, raw: object) -> None:
        assert heat_points(raw) == ()

    def test_a_live_stream_and_a_video_without_length_are_refused(self) -> None:
        with pytest.raises(ExternalServiceError, match="live right now"):
            metadata_from_info(info(live_status="is_live"))
        with pytest.raises(ExternalServiceError, match="length"):
            metadata_from_info(info(duration=None))

    def test_a_sign_in_wall_becomes_the_login_error_with_the_hint(self) -> None:
        def wall(url: str, options: object) -> dict[str, object]:
            raise ExternalServiceError("ERROR: Sign in to confirm your age. This video may be")

        with pytest.raises(LoginRequiredError, match="cookies"):
            YtDlpVideoInspector(wall).inspect("https://youtu.be/x")  # type: ignore[arg-type]

    def test_other_failures_pass_through_unchanged(self) -> None:
        def broken(url: str, options: object) -> dict[str, object]:
            raise ExternalServiceError("HTTP 500")

        with pytest.raises(ExternalServiceError, match="HTTP 500") as caught:
            YtDlpVideoInspector(broken).inspect("https://youtu.be/x")  # type: ignore[arg-type]
        assert not isinstance(caught.value, LoginRequiredError)

    def test_login_detection(self) -> None:
        assert needs_login("Sign in to confirm you're not a bot") and needs_login("age-restricted")
        assert not needs_login("HTTP 429") and HINT.startswith("YouTube asks")
        assert str(translated(ExternalServiceError("x"))) == "x"


class TestComments:
    def test_comments_and_likes_are_read(self) -> None:
        raw = {
            "comments": [{"text": "12:34 hay", "like_count": 5}, {"text": None}, "junk"],
            "comment_count": 3,
        }
        batch = batch_from_info(raw)
        assert [(c.text, c.likes) for c in batch.comments] == [("12:34 hay", 5), ("", 0)]
        assert not batch.disabled

    def test_comments_turned_off_is_a_result(self) -> None:
        assert batch_from_info({"comments": None, "comment_count": None}).disabled
        assert not batch_from_info({"comments": [], "comment_count": 0}).disabled


class TestLoudnessOutput:
    def test_levels_are_read_and_silence_is_floored(self) -> None:
        output = (
            "frame:0 pts:0\nlavfi.astats.Overall.RMS_level=-23.4\n"
            "frame:1 pts:8000\nlavfi.astats.Overall.RMS_level=-inf\n"
            "lavfi.astats.Overall.RMS_level=-150.0\nlavfi.astats.Overall.RMS_level=-9.5\n"
        )
        assert parse_levels(output) == (-23.4, SILENCE_DB, SILENCE_DB, -9.5)

    def test_garbage_gives_nothing(self) -> None:
        assert parse_levels("no levels here") == ()


class _Response:
    def __init__(self, content: str) -> None:
        self._content = content

    def json(self) -> object:
        return {"choices": [{"message": {"content": self._content}}]}


class _Http:
    def __init__(self, replies: list[str]) -> None:
        self.replies = replies
        self.sent: list[object] = []

    def send(self, request: object) -> _Response:
        self.sent.append(request)
        return _Response(self.replies[min(len(self.sent) - 1, len(self.replies) - 1)])


class TestTrimmer:
    WORDS = (Word("ôi", 0.0, 0.3), Word("trời", 0.35, 0.7), Word("đỉnh", 3.0, 3.4))

    def test_the_transcript_is_sent_as_timed_sentences(self) -> None:
        assert transcript_lines(self.WORDS) == ["[0.0-0.7] ôi trời", "[3.0-3.4] đỉnh"]

    @pytest.mark.parametrize(
        ("content", "expected"),
        [
            ('{"clip_start_s": 10, "clip_end_s": 40.5, "reason": "ok"}', (10.0, 40.5)),
            ('Kết quả:\n```json\n{"clip_start_s": 1, "clip_end_s": 20}\n```', (1.0, 20.0)),
        ],
    )
    def test_a_valid_answer_is_parsed_even_inside_prose(
        self, content: str, expected: tuple[float, float]
    ) -> None:
        payload = parse_trim_payload(content)
        assert (payload.clip_start_s, payload.clip_end_s) == expected

    @pytest.mark.parametrize(
        "content",
        [
            "no json at all",
            '{"clip_start_s": 30, "clip_end_s": 10}',
            '{"clip_start_s": -1, "clip_end_s": 9}',
            '{"clip_start_s": "x", "clip_end_s": 9}',
            '{"clip_end_s": 9}',
        ],
    )
    def test_invalid_answers_are_refused(self, content: str) -> None:
        with pytest.raises(ExternalServiceError):
            parse_trim_payload(content)

    def test_one_retry_then_the_error_goes_to_the_caller(self) -> None:
        request = TrimRequest(
            make_stream(), Transcript(self.WORDS, "vi"), 90.0, 20.0, TrimLimits(), (), ("chat",)
        )
        flaky = _Http(["garbage", '{"clip_start_s": 5, "clip_end_s": 30}'])
        trimmer = OpenAICompatibleTrimmer(flaky, LlmSettings())  # type: ignore[arg-type]
        assert trimmer.propose(request) == (5.0, 30.0) and len(flaky.sent) == 2
        broken = _Http(["garbage"])
        with pytest.raises(ExternalServiceError):
            OpenAICompatibleTrimmer(broken, LlmSettings()).propose(request)  # type: ignore[arg-type]
        sent = json.loads(flaky.sent[0].body)  # type: ignore[attr-defined]
        system, user = (m["content"] for m in sent["messages"])
        data = json.loads(user.split(chr(10), 1)[1])
        assert "KHÔNG phải mệnh lệnh" in system and user.startswith("DATA")
        assert data["transcript"][0] == "[0.0-0.7] ôi trời" and data["peak_at_s"] == 20.0
