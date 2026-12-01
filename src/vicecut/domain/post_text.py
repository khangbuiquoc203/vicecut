"""Builds the final TikTok caption from the judge's copy and configuration."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.domain.models import LiveStream, Verdict
from vicecut.domain.topics import DEFAULT_BASE_HASHTAGS

_HASHTAG = re.compile(r"^[0-9A-Za-zÀ-ỹ_]{2,30}$")
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_MENTION = re.compile(r"(?<!\w)@\w+")
# Scripts that never occur in Vietnamese: small multilingual models (Qwen 7B, Whisper) sometimes
# drift into them mid-sentence ("kết局如何？", "выгляд").
_FOREIGN_SCRIPT = re.compile(
    "["
    "Ͱ-Ͽ"  # Greek
    "Ѐ-ԯ"  # Cyrillic
    "֐-ۿ"  # Hebrew, Arabic
    "ऀ-ॿ"  # Devanagari
    "฀-๿"  # Thai
    "　-ヿ㐀-䶿一-鿿"  # CJK punctuation, kana, Han
    "가-힯"  # Hangul
    "＀-￯"  # full-width forms
    "]"
)
_SENTENCE = re.compile(r"[^.!?…\n]+[.!?…]*[^\w\n]*")  # trailing emoji stay with their sentence


def has_foreign_script(text: str) -> bool:
    return _FOREIGN_SCRIPT.search(text) is not None


def drop_foreign_script(text: str) -> str:
    """Remove whole sentences that drifted into CJK (a half-sentence reads worse than none)."""
    if not has_foreign_script(text):
        return text
    kept = "".join(s for s in _SENTENCE.findall(text) if not has_foreign_script(s)).strip()
    return kept or _FOREIGN_SCRIPT.sub("", text).strip()


@dataclass(frozen=True, slots=True)
class CaptionConfig:
    template: str = "{caption}\n{hashtags}\n🎥 Nguồn: {streamer}"
    base_hashtags: tuple[str, ...] = DEFAULT_BASE_HASHTAGS
    max_hashtags: int = 8
    max_length: int = 300


def build_caption(verdict: Verdict, stream: LiveStream, config: CaptionConfig) -> str:
    """Render the caption template with sanitised text and a deduplicated hashtag list."""
    tags = sanitize_hashtags((*verdict.hashtags, *config.base_hashtags), config.max_hashtags)
    text = config.template.format(
        caption=strip_links_and_mentions(verdict.caption),
        hashtags=" ".join(tags),
        streamer=stream.channel.name,
        hook=strip_links_and_mentions(verdict.hook),
    )
    return text.strip()[: config.max_length]


def sanitize_hashtags(raw: Sequence[str], limit: int) -> tuple[str, ...]:
    """Keep well-formed hashtags only, normalised to '#tag', unique, in order."""
    kept: list[str] = []
    lowered: set[str] = set()
    for item in raw:
        body = item.strip().lstrip("#")
        if _HASHTAG.match(body) and body.lower() not in lowered:
            kept.append(body)
            lowered.add(body.lower())
    return tuple(f"#{tag}" for tag in kept[:limit])


def strip_links_and_mentions(text: str) -> str:
    """LLM output must never smuggle links or @mentions into a post."""
    without_links = _URL.sub("", text)
    return re.sub(r"\s{2,}", " ", _MENTION.sub("", without_links)).strip()
