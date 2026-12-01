"""What the AI judge is told about the audience at a moment: plain numbers and the viewers' words.

Measured (2026-11-27, 29 moments of three GTA VI videos, qwen2.5:14b): told only the transcript,
the judge rated real chat bursts 2-6 and rejected every moment of three scans; told the chat rate
against the stream's average, the comments that name the moment and the loudness, as numbers with
no adjectives, it rated chat bursts 6-9 and loud-only moments 1-3. Wording that interprets the
numbers ("chat bùng nổ") made it rate everything 7-8, so the lines stay factual.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from vicecut.domain.comment_signals import StampedComment
from vicecut.domain.errors import DomainError

CHAT_LAG_S = 15.0  # viewers type after the event: a moment's chat runs on past its end
COMMENT_MARGIN_S = 10.0  # people round the time they write
MAX_VIEWER_COMMENTS = 5


def chat_ratio(
    times: Sequence[float], start_s: float, end_s: float, duration_s: float
) -> float | None:
    """Messages per second in ``[start, end + lag]`` against the whole stream's rate; ``None``
    without chat."""
    if end_s <= start_s or duration_s <= 0:
        raise DomainError(f"bad chat window {start_s}-{end_s} in {duration_s} s")
    if not times:
        return None
    window_end = end_s + CHAT_LAG_S
    inside = sum(1 for t in times if start_s <= t <= window_end)
    average = len(times) / duration_s
    return (inside / (window_end - start_s)) / average


def comments_about(
    comments: Sequence[StampedComment], start_s: float, end_s: float
) -> tuple[str, ...]:
    """The texts of the comments naming a time in the region, the most liked first."""
    low, high = start_s - COMMENT_MARGIN_S, end_s + COMMENT_MARGIN_S
    about = [c for c in comments if any(low <= t <= high for t in c.times)]
    about.sort(key=lambda c: -c.likes)
    return tuple(c.text for c in about[:MAX_VIEWER_COMMENTS])


def audience_evidence(signals: Mapping[str, float], comments: Sequence[str]) -> tuple[str, ...]:
    """One factual line per signal, the strongest kinds first."""
    lines: list[str] = []
    if "chat_ratio" in signals:
        lines.append(f"chat gấp {signals['chat_ratio']:.1f} lần nhịp trung bình của buổi live")
    if "score.heatmap" in signals:
        lines.append("YouTube đánh dấu đây là đoạn được xem lại nhiều nhất (Most replayed)")
    lines.extend(f"bình luận khán giả nhắc tới mốc này: {text}" for text in comments)
    if "over_baseline_db" in signals:
        db, seconds = signals["over_baseline_db"], signals.get("duration_s", 0.0)
        lines.append(f"âm thanh to hơn nền {db:.0f} dB trong {seconds:.0f} s")
    return tuple(lines)
