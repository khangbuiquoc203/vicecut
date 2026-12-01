"""A region of a past video as a moment candidate, with what the audience did there.

The chat sample runs on past the region's end (viewers type after the event); the chat rate against
the stream's average and the comments naming the moment go to the AI judge as evidence
(``domain.audience_evidence``).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from vicecut.domain.audience_evidence import CHAT_LAG_S, chat_ratio, comments_about
from vicecut.domain.comment_signals import StampedComment
from vicecut.domain.models import ChatLine, ChatMessage, MomentCandidate, TimeWindow
from vicecut.domain.region_model import Region
from vicecut.domain.scoring import sample_messages
from vicecut.domain.video import VideoMetadata

CHAT_SAMPLE = 40


@dataclass(frozen=True, slots=True)
class Audience:
    """What the viewers left: the chat replay (empty while it loads, or for an upload) and the
    comments that name a time."""

    chat: Sequence[ChatMessage] = ()
    comments: Sequence[StampedComment] = ()


def region_candidate(
    moment_id: str, region: Region, video: VideoMetadata, audience: Audience
) -> MomentCandidate:
    start, end = region.start_s, region.end_s
    reacting = tuple(m for m in audience.chat if start <= m.t <= end + CHAT_LAG_S)
    sample = sample_messages(reacting, CHAT_SAMPLE)
    signals = {f"score.{name}": score for name, score in region.source_scores.items()}
    signals.update(region.detail)
    signals["peak_s"] = region.peak_s
    ratio = chat_ratio([m.t for m in audience.chat], start, end, video.duration_s or end)
    if ratio is not None:
        signals["chat_ratio"] = round(ratio, 2)
    return MomentCandidate(
        id=moment_id,
        stream=video.stream,
        window=TimeWindow(start, end),
        chat_score=region.score,
        signals=signals,
        chat_sample=tuple(m.text for m in sample),
        spike_offset_s=region.peak_s - start,
        chat_lines=tuple(ChatLine(m.t - start, m.author, m.text) for m in sample),
        viewer_comments=comments_about(audience.comments, start, end),
    )
