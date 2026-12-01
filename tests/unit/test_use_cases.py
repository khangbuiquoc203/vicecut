import threading
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from tests.fakes import (
    FakeClock,
    FakeEditor,
    FakeFootage,
    FakeHookWriter,
    FakeJudge,
    FakeNotifier,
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
from vicecut.application.detect import FixedDetection, MomentDetector
from vicecut.application.judging import FallbackJudge, HeuristicJudge
from vicecut.application.live import (
    LiveSession,
    LiveStreamCollector,
    LiveSupervisor,
    StaticWatchlist,
    WatchSettings,
)
from vicecut.application.ports import JudgeInput
from vicecut.application.produce import ClipProducer, ProducerDeps, ProducerSettings
from vicecut.application.progress import use_progress
from vicecut.application.progress_tracker import ProgressTracker
from vicecut.application.publish import PublishService, PublishSettings
from vicecut.application.publish_router import UniformPublishers
from vicecut.application.screen_checks import ScreenTools
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.application.use_cases.job_handlers import SCAN_VOD_STAGES
from vicecut.domain.cadence import CadencePolicy
from vicecut.domain.errors import DomainError
from vicecut.domain.models import (
    Channel,
    ChatLine,
    LiveStream,
    MomentCandidate,
    MomentStatus,
    PublicationStatus,
    TimeWindow,
    Transcript,
    Word,
)
from vicecut.domain.post_text import CaptionConfig
from vicecut.domain.profanity import ProfanityFilter
from vicecut.domain.progress import ItemStatus, JobProgress
from vicecut.domain.scoring import ScoringConfig
from vicecut.domain.spike import SpikeConfig

HYPE_CHAT = chat_burst(0, 120, 0.5, "ok") + chat_burst(120, 10, 8.0, "vãi đỉnh quá =))")


def detector() -> MomentDetector:
    return MomentDetector(FixedDetection(SpikeConfig(), ScoringConfig()), SequentialIds("m"))


@dataclass
class ProducerFakes:
    judge: FakeJudge = field(default_factory=FakeJudge)
    editor: FakeEditor = field(default_factory=FakeEditor)
    renderer: FakeRenderer = field(default_factory=FakeRenderer)
    hook_writer: FakeHookWriter = field(default_factory=FakeHookWriter)
    contexts: InMemoryHookContexts = field(default_factory=InMemoryHookContexts)
    store: InMemoryStore = field(default_factory=InMemoryStore)
    screen: ScreenTools = field(default_factory=ScreenTools)


def producer(
    tmp_path: Path, judge: FakeJudge | None = None, fakes: ProducerFakes | None = None
) -> tuple[ClipProducer, InMemoryStore]:
    f = fakes or ProducerFakes(judge=judge or FakeJudge())
    subtitles = SubtitlePipeline(FakeTranscriber(), f.editor, ProfanityFilter())
    deps = ProducerDeps(
        FakeFootage(), subtitles, f.judge, f.hook_writer, f.renderer, f.store, f.contexts, f.screen
    )
    settings = ProducerSettings(work_root=tmp_path / "work", clips_dir=tmp_path / "clips")
    return ClipProducer(deps, settings), f.store


def candidate(video_id: str = "vid1", start: float = 10.0, auto: bool = False) -> MomentCandidate:
    return MomentCandidate("m1", make_stream(video_id, auto), TimeWindow(start, start + 40), 0.8)


def publish_service(
    store: InMemoryStore,
    publisher: FakePublisher,
    clock: FakeClock,
    accounts: tuple[str, ...] = ("a1",),
) -> PublishService:
    settings = PublishSettings(accounts, CaptionConfig(), CadencePolicy(max_per_day=6))
    publishers = dict.fromkeys(accounts, publisher)
    return PublishService(
        publishers, store, lambda: settings, clock, SequentialIds("p"), FakeNotifier()
    )


class TestMomentDetector:
    def test_emits_candidate_after_post_roll_with_hype_sample(self) -> None:
        found = list(detector().detect(make_stream(), HYPE_CHAT))
        assert len(found) == 1
        assert found[0].window.start == pytest.approx(found[0].window.end - 45, abs=0.01)
        assert any("vãi" in text for text in found[0].chat_sample)

    def test_spike_position_and_timed_chat_are_relative_to_the_clip(self) -> None:
        found = next(iter(detector().detect(make_stream(), HYPE_CHAT)))
        assert found.spike_offset_s == pytest.approx(SpikeConfig().pre_roll_s, abs=0.01)
        assert found.chat_lines
        assert all(0 <= c.offset_s <= found.window.duration for c in found.chat_lines)
        assert [c.text for c in found.chat_lines] == list(found.chat_sample)

    def test_low_hype_spike_is_dropped(self) -> None:
        strict = MomentDetector(
            FixedDetection(SpikeConfig(), ScoringConfig(min_chat_score=0.99)), SequentialIds()
        )
        assert list(strict.detect(make_stream(), HYPE_CHAT)) == []


class TestClipProducer:
    def test_happy_path_renders_and_records(self, tmp_path: Path) -> None:
        clip_producer, store = producer(tmp_path)
        produced = clip_producer.produce(candidate())
        assert produced is not None
        assert produced.clip.path.exists()
        assert store.statuses["m1"][0] is MomentStatus.RENDERED

    def test_low_score_is_rejected(self, tmp_path: Path) -> None:
        clip_producer, store = producer(tmp_path, FakeJudge(score=3))
        assert clip_producer.produce(candidate()) is None
        assert store.statuses["m1"][0] is MomentStatus.REJECTED

    def test_overlapping_moment_is_skipped(self, tmp_path: Path) -> None:
        clip_producer, _ = producer(tmp_path)
        assert clip_producer.produce(candidate(start=10)) is not None
        assert clip_producer.produce(candidate(start=30)) is None

    def test_external_failure_marks_failed(self, tmp_path: Path) -> None:
        clip_producer, store = producer(tmp_path, FakeJudge(fail=True))
        assert clip_producer.produce(candidate()) is None
        assert store.statuses["m1"][0] is MomentStatus.FAILED


class TestPublishService:
    def _produced(self, tmp_path: Path, auto: bool = False):  # type: ignore[no-untyped-def]
        clip_producer, _ = producer(tmp_path)
        result = clip_producer.produce(candidate(auto=auto))
        assert result is not None
        return result

    def test_queue_then_publish_respects_spacing(self, tmp_path: Path) -> None:
        store, publisher, clock = InMemoryStore(), FakePublisher(), FakeClock()
        service = publish_service(store, publisher, clock)
        produced = self._produced(tmp_path)
        service.enqueue(produced)
        service.enqueue(produced)
        assert len(service.publish_due()) == 1
        assert service.publish_due() == []
        clock.advance(minutes=91)
        assert len(service.publish_due()) == 1
        assert "Nguồn:" in publisher.posts[0][2]

    def test_auto_discovered_channels_are_held_until_approved(self, tmp_path: Path) -> None:
        store, publisher, clock = InMemoryStore(), FakePublisher(), FakeClock()
        service = publish_service(store, publisher, clock)
        held = service.enqueue(self._produced(tmp_path, auto=True))
        assert held.status is PublicationStatus.HELD
        assert service.publish_due() == []
        service.approve(held.id)
        assert len(service.publish_due()) == 1

    def test_failed_upload_is_recorded(self, tmp_path: Path) -> None:
        store, clock = InMemoryStore(), FakeClock()
        service = publish_service(store, FakePublisher(fail=True), clock)
        service.enqueue(self._produced(tmp_path))
        [result] = service.publish_due()
        assert result.status is PublicationStatus.FAILED

    def test_load_is_spread_across_accounts(self, tmp_path: Path) -> None:
        service = publish_service(InMemoryStore(), FakePublisher(), FakeClock(), ("a1", "a2"))
        produced = self._produced(tmp_path)
        accounts = {service.enqueue(produced).account for _ in range(2)}
        assert accounts == {"a1", "a2"}

    def test_enqueue_without_an_account_asks_for_one(self, tmp_path: Path) -> None:
        service = publish_service(InMemoryStore(), FakePublisher(), FakeClock(), ())
        with pytest.raises(DomainError, match="Accounts page"):
            service.enqueue(self._produced(tmp_path))

    def test_accounts_added_later_are_used_at_once(self, tmp_path: Path) -> None:
        names: list[str] = []
        settings = lambda: PublishSettings(tuple(names), CaptionConfig(), CadencePolicy())  # noqa: E731
        service = PublishService(
            UniformPublishers(FakePublisher()),
            InMemoryStore(),
            settings,
            FakeClock(),
            SequentialIds("p"),
            FakeNotifier(),
        )
        names.append("late")
        assert service.enqueue(self._produced(tmp_path)).account == "late"


class TestJudging:
    def test_fallback_used_when_primary_fails(self) -> None:
        request = JudgeInput(make_stream(), Transcript((), "vi"), ("vãi",), 0.73)
        verdict = FallbackJudge(FakeJudge(fail=True), HeuristicJudge()).judge(request)
        assert verdict.viral_score == 7
        assert verdict.hook == ""  # written by the hook writer later


@dataclass
class FakeFinder:
    live: dict[str, LiveStream] = field(default_factory=dict)

    def find_live(self, channel: Channel) -> LiveStream | None:
        return self.live.get(channel.channel_id)


@dataclass
class FakeDiscovery:
    streams: list[LiveStream] = field(default_factory=list)

    def discover(self) -> list[LiveStream]:
        return self.streams


@dataclass
class FakeHandle:
    alive: bool = True

    def is_alive(self) -> bool:
        return self.alive

    def stop(self) -> None:
        self.alive = False

    def join(self, timeout: float) -> None:
        pass


class TestLiveSupervisor:
    def test_starts_watchlist_first_and_caps_sessions(self) -> None:
        mine = make_stream("mine", viewers=100, live=True)
        trending = [
            make_stream(f"t{i}", auto=True, viewers=10_000 + i, live=True) for i in range(3)
        ]
        started: dict[str, FakeHandle] = {}

        def start(stream: LiveStream) -> FakeHandle:
            started[stream.video_id] = FakeHandle()
            return started[stream.video_id]

        collector = LiveStreamCollector(
            FakeFinder({mine.channel.channel_id: mine}),
            FakeDiscovery(trending),
            WatchSettings(watchlist=StaticWatchlist((mine.channel,))),
        )
        supervisor = LiveSupervisor(collector, max_sessions=lambda: 2, start_session=start)
        supervisor.tick()
        assert list(started) == ["mine", "t2"]
        started["mine"].alive = False
        supervisor.tick()
        assert "mine" in supervisor.active_video_ids


@dataclass
class FakeRecorder:
    events: list[str] = field(default_factory=list)

    def start(self, stream: LiveStream) -> None:
        self.events.append(f"start:{stream.video_id}")

    def stop(self, stream: LiveStream) -> None:
        self.events.append(f"stop:{stream.video_id}")


def test_live_session_records_and_sinks_candidates() -> None:
    recorder, sunk = FakeRecorder(), []
    session = LiveSession(ListChat(HYPE_CHAT), recorder, detector(), sunk.append)
    session.run(make_stream(live=True), threading.Event())
    assert len(sunk) == 1
    assert recorder.events == ["start:vid1", "stop:vid1"]


@dataclass
class Collector:
    lines: list[str] = field(default_factory=list)

    def publish(self, progress: JobProgress, force: bool) -> None:
        """Snapshots are read from the tracker itself."""

    def log(self, message: str) -> None:
        self.lines.append(message)


class FakeResolver:
    def resolve(self, url: str) -> LiveStream:
        return make_stream("vod")


def test_rejected_moment_is_listed_with_its_reason(tmp_path: Path) -> None:
    clock, sink = FakeClock(), Collector()
    tracker = ProgressTracker(SCAN_VOD_STAGES, clock, sink)
    fakes = ProducerFakes(judge=FakeJudge(score=3))
    with use_progress(tracker):
        producer(tmp_path, fakes=fakes)[0].produce(candidate())
    (item,) = tracker.progress.items
    assert item.status is ItemStatus.REJECTED and "score 3" in (item.reason or "")
    assert tracker.progress.stage("rendering").items_done == 0  # never rendered
    assert any("rejected by AI: score 3" in line for line in sink.lines)


def test_reviewed_subtitles_hook_and_caption_are_censored(tmp_path: Path) -> None:
    line = (Word("đéo", 0.0, 0.3), Word("hiểu", 0.3, 0.6), Word("gì", 0.6, 0.9))
    fakes = ProducerFakes(
        judge=FakeJudge(caption="vcl thật"),
        editor=FakeEditor(Transcript(line, "vi", (line,))),
        hook_writer=FakeHookWriter(text="Đéo ai ngờ"),
    )
    result = producer(tmp_path, fakes=fakes)[0].produce(candidate())
    assert result is not None
    rendered = fakes.renderer.requests[0].transcript
    assert [w.text for w in rendered.words] == ["đ**", "hiểu", "gì"]
    assert [w.text for w in rendered.lines[0]] == ["đ**", "hiểu", "gì"]
    assert fakes.renderer.requests[0].hook == "Đ** ai ngờ"
    assert result.verdict.hook == "Đ** ai ngờ" and result.verdict.caption == "v** thật"
    assert fakes.editor.contexts == ["Streamer vid1. Live vid1"]


def test_hook_is_written_only_for_clips_that_pass_and_context_is_kept(tmp_path: Path) -> None:
    rejected = ProducerFakes(judge=FakeJudge(score=3))
    producer(tmp_path, fakes=rejected)[0].produce(candidate())
    assert rejected.hook_writer.requests == []  # no LLM spent on a rejected clip
    passed = ProducerFakes()
    moment = replace(candidate(), spike_offset_s=30.0, chat_lines=(ChatLine(31, "u", "=)))"),))
    producer(tmp_path, fakes=passed)[0].produce(moment)
    request = passed.hook_writer.requests[0]
    assert request.spike_offset_s == 30.0 and request.chat_lines == moment.chat_lines
    assert passed.contexts.load("m1").request == request
    assert passed.store.clips["m1"][1].hook == "Ủa xe tôi đâu"
