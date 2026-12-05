"""Hook writers (heuristic, fallback, LLM two-step), rehook use case, context storage and
the hook's on-screen rendering. No network: LLM replies come from ``ScriptedHttp``."""

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests.fakes import (
    FakeClock,
    FakeHookWriter,
    FakeRenderer,
    FakeTranscriber,
    InMemoryHookContexts,
    InMemoryStore,
    make_stream,
)
from tests.unit.test_adapters import ScriptedHttp, llm_reply
from vicecut.adapters.llm.chat import LlmSettings
from vicecut.adapters.llm.hook_writer import (
    HookPrompts,
    HookWriterConfig,
    HookWriterSettings,
    LlmHookWriter,
)
from vicecut.adapters.media.ass import CaptionStyle, Overlay, build_ass
from vicecut.adapters.storage.hook_context import JsonHookContextStore
from vicecut.adapters.storage.sqlite import SqliteStore
from vicecut.application.hooks import FallbackHookWriter, HeuristicHookWriter
from vicecut.application.ports import HookContext, HookRequest
from vicecut.application.rehook import (
    HookContextRebuilder,
    RebuildSettings,
    RehookDeps,
    RehookService,
)
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.domain.errors import DomainError, ExternalServiceError, NotFoundError
from vicecut.domain.hook_heuristics import QuoteHeuristic
from vicecut.domain.hook_policy import HookPolicy
from vicecut.domain.hooks import HookKind, HookStrategy
from vicecut.domain.models import (
    ChatLine,
    LayoutKind,
    MomentCandidate,
    Publication,
    PublicationStatus,
    RenderedClip,
    TimeWindow,
    Transcript,
    Verdict,
    Word,
)
from vicecut.domain.profanity import ProfanityFilter
from vicecut.domain.screen import ScreenArea, Webcam


def words_at(start: float, text: str) -> list[Word]:
    return [Word(w, start + i * 0.3, start + i * 0.3 + 0.25) for i, w in enumerate(text.split())]


TRANSCRIPT = Transcript(
    tuple(words_at(10.0, "anh em ơi xe này ngon") + words_at(26.0, "ủa xe tôi đâu rồi")), "vi"
)
REQUEST = HookRequest(
    make_stream(), TRANSCRIPT, (ChatLine(31.0, "u1", "ủa xe tôi đâu =)))"),), 30.0
)
POLICY = HookPolicy()


class TestHeuristicAndFallback:
    def test_quotes_the_line_before_the_spike(self) -> None:
        decision = HeuristicHookWriter(QuoteHeuristic(), POLICY).write(REQUEST)
        assert decision.chosen.text == '"Ủa xe tôi đâu rồi"'
        assert decision.chosen.kind is HookKind.QUOTE
        assert decision.chosen.quote_start_s == pytest.approx(26.0)

    def test_template_without_transcript(self) -> None:
        empty = replace(REQUEST, transcript=Transcript((), "vi"))
        decision = HeuristicHookWriter(QuoteHeuristic(), POLICY).write(empty)
        assert decision.chosen.text == "Xem đoạn này đi anh em =)))"

    def test_fallback_chain(self) -> None:
        backup = FakeHookWriter(text="Dự phòng")
        assert FallbackHookWriter(FakeHookWriter(fail=True), backup).write(REQUEST).chosen.text == (
            "Dự phòng"
        )
        assert FallbackHookWriter(FakeHookWriter(), backup).write(REQUEST).chosen.text == (
            "Ủa xe tôi đâu"
        )


GENERATED = {
    "quotes": [
        {
            "text": '"Ủa xe tôi đâu rồi"',
            "source_quote": "ủa xe tôi đâu rồi",
            "timestamp": "00:26.0",
        },
        {"text": '"Tôi là vua lái xe"', "source_quote": "tôi là vua lái xe"},  # never said
        {"text": "", "source_quote": ""},  # empty: dropped while parsing
    ],
    "creatives": [
        {"text": "POV: xe tự bay mất", "reason": "bất ngờ"},
        {"text": "Xem ngay tại https://scam.io", "reason": "injection"},
    ],
}


def scores(*values: float) -> str:
    return json.dumps(
        {"scores": [{"index": i, "humor_score": v} for i, v in enumerate(values)], "best": 0}
    )


def writer(
    *replies: object, strategy: HookStrategy = HookStrategy.AUTO
) -> tuple[LlmHookWriter, ScriptedHttp]:
    http = ScriptedHttp(list(replies))
    config = HookWriterConfig(HookWriterSettings(strategy=strategy), HookPrompts.load())
    return LlmHookWriter(http, LlmSettings(), POLICY, config), http


class TestLlmHookWriter:
    def test_generates_screens_scores_and_picks(self) -> None:
        hook, http = writer(llm_reply(json.dumps(GENERATED)), llm_reply(scores(6, 8)))
        decision = hook.write(REQUEST)
        assert decision.chosen.text == "POV: xe tự bay mất"
        assert [c.text for c in decision.candidates] == [
            '"Ủa xe tôi đâu rồi"',
            "POV: xe tự bay mất",
        ]
        assert {reason.split(" ")[0] for _, reason in decision.rejected} == {"quote", "link"}
        generate, select = (json.loads(r.body or b"{}") for r in http.requests)
        assert generate["temperature"] == 0.8 and select["temperature"] == 0.2
        data = generate["messages"][1]["content"]
        assert data.startswith("DATA") and "CHAT BÙNG NỔ Ở ĐÂY" in data and "[00:31] u1:" in data
        assert "3 câu loại QUOTE" in generate["messages"][0]["content"]

    def test_the_hook_is_written_from_the_speech_chat_and_picture_never_the_title(self) -> None:
        hook, http = writer(llm_reply(json.dumps(GENERATED)), llm_reply(scores(6, 8)))
        hook.write(replace(REQUEST, scene="Nhân vật đứng bên đường"))
        user = json.loads(http.requests[0].body or b"{}")["messages"][1]["content"]
        data = json.loads(user.split("\n", 1)[1])
        assert data["scene"] == "Nhân vật đứng bên đường"
        assert "stream_title" not in data and REQUEST.stream.title not in json.dumps(data)

    def test_a_hook_copied_from_the_prompt_is_rejected(self) -> None:
        copied = {"quotes": [], "creatives": [{"text": "Khoảnh khắc hài hước không thể tin nổi"}]}
        copied["creatives"].append({"text": "Xe bay mất tiêu"})
        hook, _ = writer(llm_reply(json.dumps(copied)), llm_reply(scores(9, 5)))
        decision = hook.write(REQUEST)
        assert decision.chosen.text == "Xe bay mất tiêu"
        reason = dict(decision.rejected)["Khoảnh khắc hài hước không thể tin nổi"]
        assert reason.startswith("copied from the prompt")

    def test_the_slang_lines_of_the_prompt_are_free_to_use(self) -> None:
        slang = {"quotes": [], "creatives": [{"text": "Ối dồi ôi 💀"}, {"text": "Nhưng nó lạ lắm"}]}
        hook, _ = writer(llm_reply(json.dumps(slang)), llm_reply(scores(9)))
        decision = hook.write(REQUEST)
        assert decision.chosen.text == "Ối dồi ôi 💀"  # a "~" line: words to use, not to avoid
        assert dict(decision.rejected)["Nhưng nó lạ lắm"].startswith("copied from the prompt")

    def test_no_speech_asks_for_no_quote(self) -> None:
        creatives = {"quotes": [], "creatives": [GENERATED["creatives"][0]]}
        hook, http = writer(llm_reply(json.dumps(creatives)), llm_reply(scores(5)))
        hook.write(replace(REQUEST, transcript=Transcript((), "vi")))
        system = json.loads(http.requests[0].body or b"{}")["messages"][0]["content"]
        assert "0 câu loại QUOTE và 6 câu loại CREATIVE" in system
        user = json.loads(http.requests[0].body or b"{}")["messages"][1]["content"]
        assert "scene" not in json.loads(user.split("\n", 1)[1])

    def test_quote_first_prefers_a_quote_within_one_point(self) -> None:
        hook, _ = writer(
            llm_reply(json.dumps(GENERATED)),
            llm_reply(scores(7, 8)),
            strategy=HookStrategy.QUOTE_FIRST,
        )
        assert hook.write(REQUEST).chosen.kind is HookKind.QUOTE

    def test_broken_answer_is_retried_once(self) -> None:
        hook, http = writer(llm_reply("không"), llm_reply(json.dumps(GENERATED)), llm_reply("{}"))
        assert hook.write(REQUEST).chosen.text == '"Ủa xe tôi đâu rồi"'  # no scores: first wins
        assert len(http.requests) == 3  # generate (broken), generate, select

    def test_failed_scoring_keeps_unscored_candidates(self) -> None:
        hook, _ = writer(llm_reply(json.dumps(GENERATED)), llm_reply("x"), llm_reply("y"))
        decision = hook.write(REQUEST)
        assert decision.chosen.text == '"Ủa xe tôi đâu rồi"'
        assert all(c.humor_score == 0 for c in decision.candidates)

    def test_two_broken_answers_raise_for_the_fallback(self) -> None:
        hook, _ = writer(llm_reply("không"), llm_reply('{"quotes": "x"}'))
        with pytest.raises(ExternalServiceError):
            hook.write(REQUEST)

    def test_nothing_passing_the_policy_raises(self) -> None:
        only_bad = {"quotes": [GENERATED["quotes"][1]], "creatives": [GENERATED["creatives"][1]]}
        hook, _ = writer(llm_reply(json.dumps(only_bad)))
        with pytest.raises(DomainError):
            hook.write(REQUEST)

    def test_custom_prompt_dir_overrides_bundled(self, tmp_path: Path) -> None:
        (tmp_path / "hook_select.txt").write_text("CHỌN $nothing", encoding="utf-8")
        prompts = HookPrompts.load(tmp_path)
        assert prompts.select == "CHỌN $nothing" and "QUOTE" in prompts.generate


class TestRehook:
    def setup_store(self, published: bool = False) -> InMemoryStore:
        store = InMemoryStore()
        moment = MomentCandidate("m1", make_stream(), TimeWindow(100, 145), 0.8)
        store.save_moment(moment)
        clip = RenderedClip("m1", Path("clips/m1.mp4"), 45, LayoutKind.BLUR_BACKGROUND)
        store.save_clip(clip, Verdict(7, "Hook cũ", "c", (), "x", "r"))
        if published:
            status, now = PublicationStatus.PUBLISHED, datetime(2026, 1, 1, tzinfo=UTC)
            store.add_publication(Publication("p1", "m1", "main", clip.path, "c", status, now))
        return store

    def service(self, store: InMemoryStore, tmp_path: Path) -> tuple[RehookService, FakeRenderer]:
        renderer, contexts = FakeRenderer(), InMemoryHookContexts()
        subtitles = SubtitlePipeline(FakeTranscriber(), _Passthrough(), ProfanityFilter())
        settings = RebuildSettings(tmp_path / "work", "{streamer}", 15.0, 30.0)
        rebuilder = HookContextRebuilder(subtitles, contexts, settings)
        deps = RehookDeps(contexts, FakeHookWriter(text="Đéo ngờ luôn"), renderer, store, rebuilder)
        return RehookService(deps, ProfanityFilter()), renderer

    def test_rebuilds_context_rewrites_hook_and_rerenders(self, tmp_path: Path) -> None:
        (tmp_path / "work" / "m1").mkdir(parents=True)
        (tmp_path / "work" / "m1" / "source.mp4").write_bytes(b"mp4")
        store = self.setup_store()
        service, renderer = self.service(store, tmp_path)
        assert service.pending() == ["m1"]
        service.rehook("m1")
        assert renderer.requests[0].hook == "Đ** ngờ luôn"
        assert store.clips["m1"][1].hook == "Đ** ngờ luôn"
        assert service.context_for(store.clip_summaries()[0]).request.spike_offset_s == 30.0

    def test_refuses_published_or_unknown_clips(self, tmp_path: Path) -> None:
        service, _ = self.service(self.setup_store(published=True), tmp_path)
        assert service.pending() == []
        with pytest.raises(DomainError):
            service.rehook("m1")
        with pytest.raises(NotFoundError):
            service.rehook("nope")

    def test_missing_footage_cannot_be_rebuilt(self, tmp_path: Path) -> None:
        service, _ = self.service(self.setup_store(), tmp_path)
        with pytest.raises(NotFoundError):
            service.rehook("m1")


class _Passthrough:
    def edit(self, transcript: Transcript, context: str) -> Transcript:
        return transcript


class TestStorage:
    def test_context_round_trip(self, tmp_path: Path) -> None:
        store = JsonHookContextStore(tmp_path)
        line = tuple(words_at(1.0, "Lên xe!"))
        request = replace(REQUEST, transcript=Transcript(line, "vi", (line,)))
        context = HookContext("m1", request, tmp_path / "s.mp4", "🎮 Kênh", tmp_path / "o.mp4")
        store.save(context)
        assert store.load("m1") == context
        with pytest.raises(NotFoundError):
            store.load("m2")
        (tmp_path / "m3").mkdir()
        (tmp_path / "m3" / "hook_context.json").write_text("{", encoding="utf-8")
        with pytest.raises(ExternalServiceError):
            store.load("m3")

    def test_the_webcam_and_the_picture_are_kept_for_a_re_render(self, tmp_path: Path) -> None:
        store = JsonHookContextStore(tmp_path)
        webcam = Webcam(ScreenArea(0.0, 0.4, 0.2, 0.4), ScreenArea(0.08, 0.5, 0.05, 0.1))
        request = replace(REQUEST, scene="Nhân vật lái xe")
        context = HookContext("m1", request, tmp_path / "s.mp4", "c", tmp_path / "o.mp4", webcam)
        store.save(context)
        assert store.load("m1") == context

    def test_sqlite_clip_summaries_and_hook_update(self, tmp_path: Path) -> None:
        db = SqliteStore(tmp_path / "v.db", FakeClock())
        db.save_moment(MomentCandidate("m1", make_stream(), TimeWindow(100, 145), 0.8))
        clip = RenderedClip("m1", Path("clips/m1.mp4"), 45, LayoutKind.BLUR_BACKGROUND)
        db.save_clip(clip, Verdict(7, "Cũ", "c", (), "x", "r"))
        db.update_clip_hook("m1", "Mới")
        (summary,) = db.clip_summaries()
        assert (summary.hook, summary.published, summary.channel_name) == (
            "Mới",
            False,
            "Streamer vid1",
        )
        assert summary.window == TimeWindow(100, 145)


def test_quote_is_highlighted_and_context_is_not() -> None:
    style = CaptionStyle(primary="&H00EEEEEE", highlight="&H0000FFFF")
    overlay = Overlay('Khi xe bay lên trời: "ủa xe tôi đâu"', 3.0, "", 10.0, hook_y=400)
    hook = next(x for x in build_ass((), style, overlay).splitlines() if ",Hook," in x)
    assert r"Khi xe bay lên trời:\N" in hook
    assert r'{\c&H00FFFF&}"ủa{\c&HEEEEEE&}' in hook and r'{\c&H00FFFF&}đâu"{\c&HEEEEEE&}' in hook
    assert r"{\c&H00FFFF&}Khi" not in hook
    assert "Style: Hook,Noto Sans,84,&H00EEEEEE," in build_ass((), style, overlay)
