"""Times of a region's moment counted from the clip cut out of it."""

from __future__ import annotations

from dataclasses import replace

from vicecut.application.ports.moments import PreparedClip
from vicecut.application.progress import video_time
from vicecut.domain.clip_trim import Trim
from vicecut.domain.models import ChatLine, MomentCandidate


def trimmed(prepared: PreparedClip) -> MomentCandidate:
    """The candidate as the clip sees it: its chat and peak counted from the clip start."""
    return replace(
        prepared.candidate, spike_offset_s=prepared.spike_offset_s, chat_lines=prepared.chat_lines
    )


def label(candidate: MomentCandidate) -> str:
    return video_time(candidate.window.start + candidate.spike_offset_s)


def shifted(lines: tuple[ChatLine, ...], trim: Trim) -> tuple[ChatLine, ...]:
    """The chat lines inside the clip, counted from its start."""
    return tuple(
        replace(line, offset_s=line.offset_s - trim.start_s)
        for line in lines
        if trim.start_s <= line.offset_s <= trim.end_s
    )
