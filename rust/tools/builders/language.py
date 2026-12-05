"""Fixtures for `domain/language.py`: phrases in Vietnamese, English, both and neither."""

from __future__ import annotations

from vicecut.domain.language import looks_english, looks_vietnamese

PHRASES = [
    "Chơi GTA 6 cùng anh em",
    "chơi game",
    "ĐƯỜNG ĐUA",
    "Ăn gà",
    "đ",
    "Đ",
    "ăn",
    "ĂÂ",
    "xin chao ban",
    "what the fuck is that man",
    "Get out of my room, now!",
    "you are the one",
    "We got this, right?",
    "there is no way",
    "anh em ơi what the fuck",
    "I'm going back to the car",
    "it's my car you know",
    "Leo rank Valorant cực căng",
    "ok ok ok ok",
    "the the the",
    "THE YOU THERE IS",
    "\"the\" 'you' (is) to",
    "the\x1cyou\x1dis\x1eto\x1fnow",
    "the\u0085you is to",
    "the\u200byou\u200bis\u200bto",
    "the you is ...",
    "one, two, three, four",
    "the\tyou\nis\rto",
    "the\x0bto\x0cyou is",
    "Ỳ ỷ",
    "ǹ ň",
    "the you Ǎ is to",
    "theyou isto",
    "",
    "   ",
    "!!! ??? ... ,,,",
    "DON'T CAN'T I'M IT'S",
    "İt's the one",
    "ΣΑΣ the you is",
    "ﬁ the you is to",
    "Thằng này hay vãi",
]


def language() -> dict[str, object]:
    return {
        "phrases": [
            {"text": t, "vietnamese": looks_vietnamese(t), "english": looks_english(t)}
            for t in PHRASES
        ]
    }
