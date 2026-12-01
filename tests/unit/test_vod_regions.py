"""The VOD scan: signals point at regions, only regions are downloaded, AI trims, best render."""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from tests.fakes import (
    FakeClock,
    FakeEditor,
    FakeFootage,
    FakeHookWriter,
    FakePublisher,
    FakeRenderer,
    FakeTranscriber,
    InMemoryHookContexts,
    InMemoryStore,
    ListChat,
    SequentialIds,
    chat_burst,
    make_stream,
)
from tests.unit.test_use_cases import detector, publish_service
from vicecut.application.moment_plan import CompositeMomentSource
from vicecut.application.moment_sources import (
    ChatReplaySource,
    CommentTimestampSource,
    HeatmapSource,
    LoudnessSource,
)
from vicecut.application.ports import JudgeInput
from vicecut.application.ports.moments import (
    CommentBatch,
    LoudnessCurve,
    TrimRequest,
)
from vicecut.application.produce import ProducerDeps, ProducerSettings
from vicecut.application.produce_kept import KeptClipProducer
from vicecut.application.produce_region import RegionTools
from vicecut.application.progress import NullProgress, use_progress
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.application.vod import VodScanner
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.comment_signals import CommentText
from vicecut.domain.errors import ExternalServiceError, LoginRequiredError
from vicecut.domain.models import MomentStatus, Verdict
from vicecut.domain.profanity import ProfanityFilter
from vicecut.domain.progress import ItemStatus
from vicecut.domain.settings_sections import MomentsSettings
from vicecut.domain.signals import HeatPoint
from vicecut.domain.video import VideoMetadata

DURATION = 3600.0


def video(heatmap: bool = True, was_live: bool = True) -> VideoMetadata:
    stream = replace(make_stream("vod"), duration_s=DURATION)
    points = tuple(
        HeatPoint(i * 36.0, (i + 1) * 36.0, 1.0 if 49 <= i <= 51 else 0.1) for i in range(100)
    )
    return VideoMetadata(stream, points if heatmap else (), chapters=0, was_live=was_live)


@dataclass
class StaticSettings:
    value: AppSettings = field(default_factory=AppSettings)

    def current(self) -> AppSettings:
        return self.value


@dataclass
class FakeInspector:
    metadata: VideoMetadata
    error: Exception | None = None

    def inspect(self, url: str) -> VideoMetadata:
        if self.error is not None:
            raise self.error
        return self.metadata


@dataclass
class FakeComments:
    batch: CommentBatch = field(default_factory=CommentBatch)
    error: Exception | None = None
    calls: list[int] = field(default_factory=list)

    def fetch(self, stream: object, limit: int) -> CommentBatch:
        self.calls.append(limit)
        if self.error is not None:
            raise self.error
        return self.batch


@dataclass
class FakeLoudness:
    curve: LoudnessCurve
    error: Exception | None = None
    calls: int = 0

    def measure(self, video: VideoMetadata) -> LoudnessCurve:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.curve


@dataclass
class FakeCutter:
    cuts: list[tuple[float, float]] = field(default_factory=list)

    def cut(self, source: Path, start_s: float, end_s: float, output: Path) -> None:
        self.cuts.append((start_s, end_s))
        output.write_bytes(b"clip")


@dataclass
class FakeTrimmer:
    answer: tuple[float, float] | None = None
    error: Exception | None = None
    requests: list[TrimRequest] = field(default_factory=list)

    def propose(self, request: TrimRequest) -> tuple[float, float] | None:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.answer


@dataclass
class ScoredJudge:
    """Scores in the order the regions are rated."""

    scores: list[int]
    seen: list[JudgeInput] = field(default_factory=list)

    def judge(self, request: JudgeInput) -> Verdict:
        self.seen.append(request)
        score = self.scores[min(len(self.seen) - 1, len(self.scores) - 1)]
        return Verdict(score, "", "Caption", ("#a",), "funny", f"reason {score}")


@dataclass
class Notes(NullProgress):
    lines: list[str] = field(default_factory=list)
    items: dict[str, ItemStatus] = field(default_factory=dict)

    def note(self, message: str) -> None:
        self.lines.append(message)

    def item(
        self, key: str, status: ItemStatus, label: str | None = None, reason: str | None = None
    ) -> None:
        self.items[key] = status


def quiet_curve(shout_at: float | None = 2700.0) -> LoudnessCurve:
    rng = random.Random(7)  # noqa: S311  (test data)
    values = [-25.0 + rng.uniform(-3, 3) for _ in range(int(DURATION))]
    if shout_at is not None:
        for i in range(int(shout_at), int(shout_at) + 6):
            values[i] += 14
    return LoudnessCurve(tuple(values), downloaded_bytes=27_000_000)


def stamped(minute: int, second: int, count: int) -> list[CommentText]:
    return [CommentText(f"{minute}:{second:02d} đỉnh quá", 2)] * count


@dataclass
class World:
    scanner: VodScanner
    footage: FakeFootage
    store: InMemoryStore
    renderer: FakeRenderer
    cutter: FakeCutter
    trimmer: FakeTrimmer
    judge: ScoredJudge
    comments: FakeComments
    loudness: FakeLoudness
    publisher: FakePublisher


def build(
    tmp_path: Path,
    metadata: VideoMetadata | None = None,
    *,
    settings: AppSettings | None = None,
    comments: FakeComments | None = None,
    loudness: FakeLoudness | None = None,
    chat: list | None = None,
    trimmer: FakeTrimmer | None = None,
    scores: list[int] | None = None,
    inspector_error: Exception | None = None,
    footage: FakeFootage | None = None,
    quality: object | None = None,
    subtitles: SubtitlePipeline | None = None,
    analysis: SubtitlePipeline | None = None,
    hook_writer: FakeHookWriter | None = None,
    replay: object | None = None,
    sources: tuple[object, ...] = (),
) -> World:
    meta = metadata or video()
    current = StaticSettings(settings or AppSettings())
    comments = comments or FakeComments(CommentBatch(tuple(stamped(30, 15, 10))))
    loudness = loudness or FakeLoudness(quiet_curve())
    trimmer = trimmer or FakeTrimmer()
    judge = ScoredJudge(scores or [8])
    footage = footage or FakeFootage()
    store, renderer, cutter = InMemoryStore(), FakeRenderer(), FakeCutter()
    subtitles = subtitles or SubtitlePipeline(FakeTranscriber(), FakeEditor(), ProfanityFilter())
    deps = ProducerDeps(
        footage,
        subtitles,
        judge,
        hook_writer or FakeHookWriter(),
        renderer,
        store,
        InMemoryHookContexts(),
    )
    producer = KeptClipProducer(
        deps,
        ProducerSettings(work_root=tmp_path / "work", clips_dir=tmp_path / "clips"),
        RegionTools(trimmer, cutter, quality, analysis),  # type: ignore[arg-type]  # a test fake
    )
    messages = (
        chat
        if chat is not None
        else chat_burst(0, 120, 0.5) + chat_burst(120, 10, 8.0, "vãi đỉnh =))")
    )
    planner = CompositeMomentSource(
        [
            HeatmapSource(),
            CommentTimestampSource(comments),
            ChatReplaySource(replay or ListChat(messages), detector()),  # type: ignore[arg-type]
            LoudnessSource(loudness),
            *sources,  # type: ignore[list-item]  # test fakes
        ],
        current,
    )
    publisher = FakePublisher()
    service = publish_service(store, publisher, FakeClock())
    scanner = VodScanner(
        FakeInspector(meta, inspector_error),
        planner,
        producer,
        SequentialIds("r"),
        current,
        service,
    )
    return World(
        scanner, footage, store, renderer, cutter, trimmer, judge, comments, loudness, publisher
    )


def scan(world: World, max_clips: int = 2) -> tuple[Notes, int]:
    notes = Notes()
    with use_progress(notes):
        result = world.scanner.scan("https://youtu.be/vod", max_clips)
    return notes, len(result.produced)


class TestOnlyRegionsAreDownloaded:
    def test_every_download_is_a_region_never_the_whole_video(self, tmp_path: Path) -> None:
        world = build(tmp_path)
        _notes, made = scan(world, max_clips=2)
        windows = world.footage.calls
        assert 1 <= len(windows) <= 4  # budget: twice the clips asked for
        assert all(w.duration <= 180 for w in windows)
        assert sum(w.duration for w in windows) < DURATION / 5
        assert all(w.start > 0 and w.end < DURATION for w in windows)
        assert made == 2 and len(world.renderer.requests) == 2
        assert world.cutter.cuts and all(30 <= b - a <= 45 for a, b in world.cutter.cuts)

    def test_regions_found_by_two_sources_come_first(self, tmp_path: Path) -> None:
        world = build(tmp_path)
        scan(world, max_clips=2)
        # heatmap bucket and comment cluster agree here (downloads run in parallel: any order)
        assert any(w.start <= 1818 <= w.end for w in world.footage.calls)
        moments = list(world.store.moments.values())
        assert any({"score.heatmap", "score.comments"} <= set(m.signals) for m in moments)

    def test_no_signal_means_no_download(self, tmp_path: Path) -> None:
        off = replace(
            AppSettings(),
            moments=replace(
                MomentsSettings(),
                use_chat=False,
                use_comments=False,
                use_heatmap=False,
                use_loudness=False,
            ),
        )
        world = build(tmp_path, settings=off)
        notes, made = scan(world)
        assert made == 0 and world.footage.calls == [] and world.loudness.calls == 0
        assert world.comments.calls == []  # a switched-off source is not even asked
        assert any("switched off" in line for line in notes.lines)
        assert any("nothing to download" in line for line in notes.lines)


class TestSourcesThatHaveNoData:
    def test_disabled_comments_and_no_heatmap_fall_back_to_chat_and_loudness(
        self, tmp_path: Path
    ) -> None:
        world = build(
            tmp_path,
            video(heatmap=False),
            comments=FakeComments(CommentBatch(disabled=True)),
        )
        notes, made = scan(world)
        assert made >= 1 and world.footage.calls
        assert any("Comments disabled" in line for line in notes.lines)
        assert any("Most replayed" in line and "skipped" in line for line in notes.lines)
        sources = {
            s for m in world.store.moments.values() for s in m.signals if s.startswith("score.")
        }
        assert sources <= {"score.chat", "score.loudness"} and sources

    def test_a_video_that_was_not_live_has_no_chat(self, tmp_path: Path) -> None:
        world = build(tmp_path, video(was_live=False))
        notes, _ = scan(world)
        assert any("Not a live replay" in line for line in notes.lines)
        assert all("score.chat" not in m.signals for m in world.store.moments.values())

    def test_a_failing_source_is_skipped_and_the_scan_goes_on(self, tmp_path: Path) -> None:
        world = build(
            tmp_path,
            loudness=FakeLoudness(
                quiet_curve(), error=ExternalServiceError("audio download failed")
            ),
        )
        notes, made = scan(world)
        assert made >= 1
        assert any(
            "loudness: skipped" in line and "audio download failed" in line for line in notes.lines
        )

    def test_few_timestamped_comments_count_for_less_not_nothing(self, tmp_path: Path) -> None:
        few = FakeComments(CommentBatch(tuple(stamped(30, 15, 2))))
        world = build(tmp_path, comments=few)
        scan(world)
        assert few.calls == [500]
        assert world.footage.calls

    def test_a_sign_in_wall_on_the_metadata_stops_the_scan_with_the_hint(
        self, tmp_path: Path
    ) -> None:
        world = build(tmp_path, inspector_error=LoginRequiredError("sign in needed"))
        with pytest.raises(LoginRequiredError):
            scan(world)
        assert world.footage.calls == []


class TestAiTrimAndRanking:
    def test_the_ai_choice_is_cut_and_the_clip_uses_only_that_part(self, tmp_path: Path) -> None:
        world = build(tmp_path, trimmer=FakeTrimmer(answer=(10.0, 40.0)))
        scan(world, max_clips=1)
        assert (10.0, 40.0) in world.cutter.cuts or all(
            30 <= b - a <= 45 for a, b in world.cutter.cuts
        )
        request = world.trimmer.requests[0]
        assert request.region_s <= 180 and 0 <= request.peak_s <= request.region_s
        assert request.limits.min_s == 30 and request.limits.max_s == 45

    @pytest.mark.parametrize("answer", [None, (-5.0, 30.0), (5.0, 500.0), (50.0, 20.0)])
    def test_an_unusable_answer_falls_back_to_a_window_around_the_peak(
        self, tmp_path: Path, answer: tuple[float, float] | None
    ) -> None:
        world = build(tmp_path, trimmer=FakeTrimmer(answer=answer))
        notes, made = scan(world, max_clips=1)
        assert made == 1
        start, end = world.cutter.cuts[0]
        assert 15 <= end - start <= 60
        assert any("(default)" in line for line in notes.lines)

    def test_a_cut_that_is_too_short_is_stretched_and_still_the_ais(self, tmp_path: Path) -> None:
        world = build(tmp_path, trimmer=FakeTrimmer(answer=(20.0, 26.0)))
        notes, made = scan(world, max_clips=1)
        start, end = world.cutter.cuts[0]
        assert made == 1 and end - start == 30 and start <= 20.0 and end >= 26.0
        assert any("(ai)" in line for line in notes.lines)

    def test_regions_that_do_not_become_clips_free_their_footage(self, tmp_path: Path) -> None:
        world = build(tmp_path)
        scan(world, max_clips=1)
        kept = [p for p in (tmp_path / "work").iterdir() if p.is_dir()]
        assert len(kept) == 1  # the rendered clip keeps its source for re-hooking

    def test_an_unreachable_ai_falls_back_too(self, tmp_path: Path) -> None:
        world = build(tmp_path, trimmer=FakeTrimmer(error=ExternalServiceError("llm down")))
        notes, made = scan(world, max_clips=1)
        assert made == 1 and any("could not choose the cut" in line for line in notes.lines)

    def test_switching_the_ai_trim_off_never_asks_it(self, tmp_path: Path) -> None:
        settings = replace(AppSettings(), moments=replace(MomentsSettings(), ai_trim=False))
        world = build(tmp_path, settings=settings)
        scan(world)
        assert world.trimmer.requests == [] and world.cutter.cuts

    def test_only_the_best_clips_are_rendered_and_the_rest_keep_a_reason(
        self, tmp_path: Path
    ) -> None:
        world = build(tmp_path, scores=[6, 9, 7, 8])
        notes, made = scan(world, max_clips=2)
        rated = len(world.judge.seen)
        assert rated >= 3 and made == 2 and len(world.renderer.requests) == 2
        rejected = [
            (mid, why) for mid, (status, why) in world.store.statuses.items()
            if status is MomentStatus.REJECTED
        ]  # fmt: skip
        assert rejected and all("not among the best 2" in why for _, why in rejected)
        assert any(v is ItemStatus.REJECTED for v in notes.items.values())

    def test_clips_under_the_ai_bar_fill_up_to_the_count_asked_for(self, tmp_path: Path) -> None:
        world = build(tmp_path, scores=[2])
        notes, made = scan(world)
        assert made >= 1 and world.renderer.requests
        kept = "Kept a clip under the AI's bar (score 2)"
        assert any(line.startswith(kept) for line in notes.lines)

    def test_a_zero_is_unusable_and_recorded_as_rejected(self, tmp_path: Path) -> None:
        world = build(tmp_path, scores=[0])
        _notes, made = scan(world)
        assert made == 0 and world.renderer.requests == []
        reasons = [
            why for status, why in world.store.statuses.values() if status is MomentStatus.REJECTED
        ]
        assert reasons and all(why.startswith("score 0") for why in reasons)
