import itertools
import unicodedata
from datetime import UTC, datetime, timedelta

import pytest

from tests.fakes import chat_burst, make_stream
from vicecut.domain.cadence import CadencePolicy
from vicecut.domain.errors import DomainError
from vicecut.domain.language import looks_english, looks_vietnamese
from vicecut.domain.models import ChatMessage, TimeWindow, Transcript, Verdict, Word
from vicecut.domain.post_text import (
    CaptionConfig,
    build_caption,
    drop_foreign_script,
    sanitize_hashtags,
    strip_links_and_mentions,
)
from vicecut.domain.profanity import ProfanityFilter
from vicecut.domain.scoring import ScoringConfig, hype_density, sample_chat, score_chat
from vicecut.domain.spike import ChatSpikeDetector, Spike, SpikeConfig
from vicecut.domain.subtitles import (
    align_lines,
    looks_hallucinated,
    merge_words,
    normalize_text,
    retime,
    whisper_prompt,
)

QUIET = SpikeConfig(warmup_s=60, debounce_s=45)


def feed(detector: ChatSpikeDetector, messages: list[ChatMessage]) -> list[Spike]:
    return [s for m in messages if (s := detector.observe(m.t)) is not None]


class TestSpikeDetector:
    def test_steady_chat_never_fires(self) -> None:
        spikes = feed(ChatSpikeDetector(QUIET, 2_000), chat_burst(0, 600, 1.0))
        assert spikes == []

    def test_burst_after_quiet_baseline_fires_once_per_debounce(self) -> None:
        messages = chat_burst(0, 120, 0.5) + chat_burst(120, 10, 8.0)
        spikes = feed(ChatSpikeDetector(QUIET, 2_000), messages)
        assert len(spikes) == 1
        assert 120 <= spikes[0].at < 122
        assert spikes[0].ratio >= QUIET.ratio_for(2_000)

    def test_no_fire_during_warmup(self) -> None:
        spikes = feed(ChatSpikeDetector(QUIET, 2_000), chat_burst(0, 30, 10.0))
        assert spikes == []

    def test_two_bursts_far_apart_fire_twice(self) -> None:
        messages = (
            chat_burst(0, 120, 0.5)
            + chat_burst(120, 8, 8.0)
            + chat_burst(128, 200, 0.5)
            + chat_burst(328, 8, 8.0)
        )
        assert len(feed(ChatSpikeDetector(QUIET, 2_000), messages)) == 2

    def test_ratio_interpolates_between_small_and_large_channels(self) -> None:
        cfg = SpikeConfig()
        assert cfg.ratio_for(10) == cfg.ratio_small_channel
        assert cfg.ratio_for(10**6) == cfg.ratio_large_channel
        mid = cfg.ratio_for((cfg.small_channel_viewers + cfg.large_channel_viewers) // 2)
        assert cfg.ratio_large_channel < mid < cfg.ratio_small_channel

    def test_window_starts_before_spike(self) -> None:
        window = Spike(at=100, burst_rate=5, baseline_rate=1, ratio=5).window(QUIET)
        assert window == TimeWindow(70, 115)


class TestScoring:
    def test_hype_density_counts_vietnamese_terms(self) -> None:
        msgs = [
            ChatMessage(0, "a", "VÃI thật"),
            ChatMessage(1, "b", "=))"),
            ChatMessage(2, "c", "ok"),
        ]
        assert hype_density(msgs, ("vãi", "=))")) == pytest.approx(2 / 3)

    def test_strong_hype_spike_passes_and_weak_fails(self) -> None:
        cfg = ScoringConfig()
        hype = [ChatMessage(i, "u", "đỉnh vãi =))") for i in range(30)]
        strong = score_chat(Spike(0, 8, 1, 6), hype, cfg)
        weak = score_chat(Spike(0, 2, 1, 1.5), [ChatMessage(0, "u", "hi")], cfg)
        assert strong.passes(cfg)
        assert not weak.passes(cfg)

    def test_sample_is_evenly_spread(self) -> None:
        msgs = [ChatMessage(i, "u", str(i)) for i in range(100)]
        sample = sample_chat(msgs, 4)
        assert sample == ("0", "25", "50", "75")


class TestCadence:
    now = datetime(2026, 11, 21, 12, tzinfo=UTC)

    def test_spacing_blocks_until_elapsed(self) -> None:
        policy = CadencePolicy(max_per_day=6, min_spacing=timedelta(minutes=90))
        last = [self.now - timedelta(minutes=30)]
        assert not policy.can_post(last, self.now)
        assert policy.next_allowed_at(last, self.now) == self.now + timedelta(minutes=60)

    def test_daily_cap_uses_rolling_24h(self) -> None:
        policy = CadencePolicy(max_per_day=2, min_spacing=timedelta(minutes=1))
        times = [self.now - timedelta(hours=20), self.now - timedelta(hours=2)]
        assert policy.next_allowed_at(times, self.now) == times[0] + timedelta(days=1)

    def test_old_posts_are_ignored(self) -> None:
        policy = CadencePolicy(max_per_day=1)
        assert policy.can_post([self.now - timedelta(days=2)], self.now)


class TestPostText:
    def test_hashtags_are_sanitized_deduplicated_and_capped(self) -> None:
        tags = sanitize_hashtags(["#Gaming", "gaming", "#bad tag", "http://x", "#ĐộVui", "#a"], 5)
        assert tags == ("#Gaming", "#ĐộVui")

    def test_links_and_mentions_are_removed(self) -> None:
        assert strip_links_and_mentions("xem https://evil.io ngay @scam nhé") == "xem ngay nhé"

    def test_caption_credits_streamer(self) -> None:
        verdict = Verdict(8, "Hook", "Pha xử lý đỉnh", ("#gta6",), "clutch", "r")
        text = build_caption(verdict, make_stream("abc"), CaptionConfig())
        assert "Pha xử lý đỉnh" in text
        assert "#gta6" in text
        assert "Nguồn: Streamer abc" in text


class TestModels:
    def test_window_rejects_invalid_ranges(self) -> None:
        with pytest.raises(DomainError):
            TimeWindow(10, 5)
        with pytest.raises(DomainError):
            TimeWindow(0, 500)

    def test_verdict_score_bounds(self) -> None:
        with pytest.raises(DomainError):
            Verdict(11, "", "", (), "", "")


def test_vietnamese_detection() -> None:
    assert looks_vietnamese("Anh Ba Gaming live game cực căng")
    assert not looks_vietnamese("Just chatting with friends")


def _syllables(*texts: str, gap: float = 0.05) -> tuple[Word, ...]:
    words, t = [], 0.0
    for text in texts:
        words.append(Word(text, t, t + 0.3))
        t += 0.3 + gap
    return tuple(words)


class TestSubtitles:
    def test_normalize_composes_diacritics(self) -> None:
        decomposed = unicodedata.normalize("NFD", "hoảng  hồn ")
        assert normalize_text(decomposed) == unicodedata.normalize("NFC", "hoảng hồn")

    def test_hallucinations_and_prompt_echo(self) -> None:
        assert looks_hallucinated("Hãy subscribe cho kênh Ghiền Mì Gõ để không bỏ lỡ")
        assert looks_hallucinated("   ")
        prompt = "Trực Tiếp Game. GTA 6 #1: Chính thức đặt chân tới Vice City"
        assert looks_hallucinated("Chính thức đặt chân tới Vice City.", prompt)
        assert not looks_hallucinated("Anh em ơi cái gì vậy", prompt)

    def test_prompt_combines_hint_and_vocabulary(self) -> None:
        assert whisper_prompt("Kênh A. Tiêu đề", ["Anh Ba Gaming", " ", "GTA"]) == (
            "Kênh A. Tiêu đề. Anh Ba Gaming, GTA"
        )

    def test_merge_groups_syllables_into_words(self) -> None:
        merged = merge_words(_syllables("mọi", "người", "hoảng", "hồn"), [1, 1, 2])
        assert [w.text for w in merged] == ["mọi", "người", "hoảng hồn"]
        assert merged[2].start == pytest.approx(0.7) and merged[2].end == pytest.approx(1.35)

    def test_merge_splits_on_pause_or_clause_end(self) -> None:
        paused = merge_words(_syllables("chết", "tiệt", gap=1.0), [2])
        assert [w.text for w in paused] == ["chết", "tiệt"]
        clause = merge_words(_syllables("thôi.", "chết"), [2])
        assert [w.text for w in clause] == ["thôi.", "chết"]

    def test_merge_ignores_sizes_that_do_not_cover_words(self) -> None:
        words = _syllables("một", "hai", "ba")
        assert merge_words(words, [2, 2]) == words


def test_foreign_script_sentences_are_dropped() -> None:
    caption = "Phanh đâu rồi hả anh? 😂 Anh em đoán xem kết局如何？"
    assert drop_foreign_script(caption) == "Phanh đâu rồi hả anh? 😂"
    assert drop_foreign_script("局如何") == ""
    assert drop_foreign_script("Không sao cả =))") == "Không sao cả =))"


class TestProfanity:
    f = ProfanityFilter(["mẹ kiếp"])

    def test_masks_keeping_first_letter_and_punctuation(self) -> None:
        assert self.f.mask_text("Đéo hiểu gì cả, lồn!") == "Đ** hiểu gì cả, l**!"
        assert self.f.mask_text("vcl thật") == "v** thật"

    def test_phrases_and_extra_terms(self) -> None:
        assert self.f.mask_text("đù má nó") == "đ* m* nó"
        assert self.f.mask_text("mẹ kiếp thật") == "m* k*** thật"
        assert self.f.mask_text("mẹ ơi") == "mẹ ơi"

    def test_clean_text_and_game_names_untouched(self) -> None:
        assert self.f.mask_text("Lái xe như chơi LOL") == "Lái xe như chơi LOL"
        assert self.f.mask_text("đ** đã che") == "đ** đã che"

    def test_censor_transcript_keeps_timing_and_lines(self) -> None:
        words = _syllables("ôi", "đéo", "được")
        t = self.f.censor_transcript(Transcript(words, "vi", (words[:2], words[2:])))
        assert [w.text for w in t.words] == ["ôi", "đ**", "được"]
        assert t.words[1].start == words[1].start
        assert [w.text for w in t.lines[0]] == ["ôi", "đ**"]


class TestAlignLines:
    words = _syllables("chuyết", "xe", "chúng", "ta", "đang", "phìm", "lên", "xe")

    def test_corrected_lines_keep_whisper_timing(self) -> None:
        lines = align_lines(self.words, ["Chiếc xe chúng ta đang tìm.", "Lên xe!"])
        assert [" ".join(w.text for w in line) for line in lines] == [
            "Chiếc xe chúng ta đang tìm.",
            "Lên xe!",
        ]
        assert lines[0][1].start == self.words[1].start  # unchanged word: exact timing
        assert lines[0][0].start == self.words[0].start  # corrected word: original slot
        assert lines[1][1].end == self.words[7].end

    def test_merged_or_added_words_stay_in_order(self) -> None:
        lines = align_lines(self.words, ["Chiếc xe chúng ta đang tìm", "ơi lên xe"])
        flat = [w for line in lines for w in line]
        assert [w.text for w in flat][-3:] == ["ơi", "lên", "xe"]
        assert all(a.start <= b.start for a, b in itertools.pairwise(flat))

    def test_rewritten_text_is_rejected(self) -> None:
        assert align_lines(self.words, ["Hôm nay trời đẹp quá các bạn ạ"]) == ()
        assert align_lines(self.words, []) == ()

    def test_retime_spreads_tokens_over_original_span(self) -> None:
        timed = retime(["a", "bbb"], _syllables("x", "y", "z"))
        assert timed[0].start == 0.0 and timed[-1].end == pytest.approx(0.3 * 3 + 0.05 * 2)
        assert timed[1].start == pytest.approx(timed[0].end)


def test_english_npc_dialogue_is_detected_but_vietnamese_slang_is_not() -> None:
    assert looks_english("Right there you motherfuckers. There's no one to throw them out.")
    assert looks_english("Make room for the other guy")
    assert not looks_english("lên xe nhanh mày ơi")
    assert not looks_english("anh em ok ok game hay")  # unaccented Vietnamese + loanwords
    assert not looks_english("fuck")  # too short to judge


def test_other_scripts_are_foreign_but_vietnamese_is_not() -> None:
    assert drop_foreign_script("Anh ơi, ảnh выгляд mở hồn.") == "Anh ơi, ảnh  mở hồn."
    assert drop_foreign_script("Lên xe! Λάθος.") == "Lên xe!"
    assert drop_foreign_script("Đường đua ở Việt Nam ổn áp") == "Đường đua ở Việt Nam ổn áp"
