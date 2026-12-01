"""The audience reaches the judge: the comments naming a time are kept by their source, a region's
candidate carries the chat after the event and its rate, and the best clips are chosen fairly."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from tests.fakes import make_stream
from vicecut.application.finish_clips import ClipFinisher
from vicecut.application.moment_sources import CommentTimestampSource, ScanContext
from vicecut.application.ports.moments import CommentBatch, PreparedClip
from vicecut.application.progress import NullProgress
from vicecut.application.region_candidates import Audience, region_candidate
from vicecut.domain.clip_trim import Trim
from vicecut.domain.comment_signals import CommentText, StampedComment
from vicecut.domain.models import (
    ChatMessage,
    LiveStream,
    MomentCandidate,
    TimeWindow,
    Transcript,
    Verdict,
)
from vicecut.domain.region_model import Region
from vicecut.domain.screen import ScreenArea, Webcam
from vicecut.domain.settings_sections import MomentsSettings
from vicecut.domain.video import VideoMetadata

STREAM = LiveStream("v", make_stream().channel, "GTA 6", False, duration_s=1000.0)
VIDEO = VideoMetadata(STREAM, was_live=True)
REGION = Region(500.0, 530.0, 515.0, 0.9, {"chat": 0.9})
WEBCAM = Webcam(ScreenArea(0.0, 0.4, 0.2, 0.4), ScreenArea(0.08, 0.5, 0.05, 0.1))


def chat(times: list[float]) -> list[ChatMessage]:
    return [ChatMessage(t, "a", f"m{t:.0f}") for t in times]


class TestCandidate:
    def test_the_chat_after_the_event_and_its_rate_are_kept(self) -> None:
        messages = chat([float(t) for t in range(0, 1000, 20)] + [520.0, 535.0, 540.0])
        candidate = region_candidate("id1", REGION, VIDEO, Audience(messages))
        assert "m540" in candidate.chat_sample  # 10 s after the region: viewers type late
        assert candidate.signals["chat_ratio"] > 1.0 and candidate.id == "id1"

    def test_without_chat_there_is_no_rate_and_the_comments_still_count(self) -> None:
        comments = [StampedComment((516.0,), "đầu xuyên qua thuyền", 2)]
        candidate = region_candidate("id1", REGION, VIDEO, Audience(comments=comments))
        assert "chat_ratio" not in candidate.signals
        assert candidate.viewer_comments == ("đầu xuyên qua thuyền",)


@dataclass
class Fetcher:
    def fetch(self, stream: LiveStream, limit: int) -> CommentBatch:
        return CommentBatch((CommentText("8:35 cười xỉu", 3), CommentText("hay")))


def test_the_comment_source_keeps_the_comments_naming_a_time() -> None:
    context = ScanContext(VIDEO, MomentsSettings())
    CommentTimestampSource(Fetcher()).collect(context)
    assert [c.text for c in context.comments] == ["8:35 cười xỉu"]


@dataclass
class Producer:
    """Only what choosing the clips uses; clips named in ``other_game`` show another game, those in
    ``action`` get that much happening on screen."""

    discarded: list[str] = field(default_factory=list)
    other_game: tuple[str, ...] = ()
    action: dict[str, int] = field(default_factory=dict)
    looked_at: list[str] = field(default_factory=list)
    webcam_from: list[str] = field(default_factory=list)
    released: int = 0

    def release_picture_model(self) -> None:
        self.released += 1

    def discard(self, prepared: PreparedClip, reason: str) -> None:
        self.discarded.append(prepared.candidate.id)

    def find_webcam(self, rated: Sequence[PreparedClip]) -> Webcam | None:
        self.webcam_from = [p.candidate.id for p in rated]
        return WEBCAM

    def check_picture(self, prepared: PreparedClip) -> PreparedClip | None:
        self.looked_at.append(prepared.candidate.id)
        if prepared.candidate.id in self.other_game:
            self.discard(prepared, "the picture is not GTA VI")
            return None
        return replace(prepared, scene="cảnh GTA", action=self.action.get(prepared.candidate.id))


def prepared(name: str, score: int, meets: bool, audience: float) -> PreparedClip:
    candidate = MomentCandidate(name, STREAM, TimeWindow(0, 30), audience)
    verdict = Verdict(score, "", "c", (), "funny", "r")
    trim = Trim(0.0, 20.0, "ai")
    transcript = Transcript((), "vi")
    return PreparedClip(candidate, Path(name), transcript, verdict, trim, (), 0.0, 480, meets)


def test_clips_at_the_bar_come_first_then_the_score_then_the_audience() -> None:
    producer = Producer()
    finisher = ClipFinisher(producer)  # type: ignore[arg-type]  # only discard is used here
    items = [
        prepared("under", 5, False, 1.0),
        prepared("bar-weak", 6, True, 0.1),
        prepared("bar-strong", 6, True, 0.9),
        prepared("top", 8, True, 0.2),
    ]
    best = finisher._chosen(items, 3, 2, NullProgress())
    assert [p.candidate.id for p in best] == ["top", "bar-strong", "bar-weak"]
    assert producer.discarded == ["under"]


def test_a_clip_of_another_game_gives_its_place_to_the_next_best() -> None:
    producer = Producer(other_game=("top",))
    finisher = ClipFinisher(producer)  # type: ignore[arg-type]  # only the choice is used here
    items = [prepared("top", 9, True, 0.9), prepared("b", 7, True, 0.5)]
    items += [
        prepared("c", 6, True, 0.4),
        prepared("d", 5, False, 0.3),
        prepared("e", 4, False, 0.1),
    ]
    best = finisher._chosen(items, 1, 2, NullProgress())
    assert [p.candidate.id for p in best] == ["b"]
    assert sorted(producer.looked_at) == ["b", "c", "top"]  # two pass for one kept: not "d"
    assert producer.released == 1  # the vision model leaves the GPU once, after every check
    assert sorted(producer.discarded) == ["c", "d", "e", "top"]


def test_among_the_clips_looked_at_a_wild_picture_wins_over_a_calm_one() -> None:
    producer = Producer(action={"calm": 1, "crash": 9, "walk": 2, "fight": 6})
    finisher = ClipFinisher(producer)  # type: ignore[arg-type]  # only the choice is used here
    items = [prepared("calm", 8, True, 0.9), prepared("crash", 6, True, 0.3)]
    items += [prepared("walk", 6, True, 0.5), prepared("fight", 5, False, 0.2)]
    best = finisher._chosen(items, 2, 2, NullProgress())
    assert [p.candidate.id for p in best] == ["crash", "calm"]  # three looked at for two kept
    assert sorted(producer.discarded) == ["fight", "walk"]


def test_the_webcam_is_looked_for_in_every_rated_clip_before_any_is_dropped() -> None:
    producer = Producer()
    finisher = ClipFinisher(producer)  # type: ignore[arg-type]  # only the choice is used here
    items = [prepared(name, 6, True, 0.5) for name in ("a", "b", "c")]
    best = finisher._chosen(items, 1, 2, NullProgress())
    assert sorted(producer.webcam_from) == ["a", "b", "c"]
    assert best[0].webcam == WEBCAM and best[0].scene == "cảnh GTA"
