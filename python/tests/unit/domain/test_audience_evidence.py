"""What the AI judge is told about why a moment was chosen: plain numbers and the viewers' words."""

from __future__ import annotations

import pytest

from vicecut.domain.audience_evidence import (
    CHAT_LAG_S,
    MAX_VIEWER_COMMENTS,
    audience_evidence,
    chat_ratio,
    comments_about,
)
from vicecut.domain.comment_signals import CommentText, StampedComment, stamped_comments
from vicecut.domain.errors import DomainError


class TestChatRatio:
    def test_the_window_rate_against_the_stream_average(self) -> None:
        times = [float(t) for t in range(0, 1000, 10)]  # 1 message every 10 s
        times += [500.0 + i * 0.5 for i in range(80)]  # 80 more in 40 s
        ratio = chat_ratio(times, 500.0, 525.0, 1000.0)
        assert ratio == pytest.approx((85 / 40) / (180 / 1000), rel=0.01)  # 500-540 s: 5 + 80

    def test_the_window_runs_on_for_the_chat_lag(self) -> None:
        late = [530.0, 535.0]  # after the region's end: viewers type after the event
        assert chat_ratio(late, 500.0, 525.0, 1000.0) > 0
        assert CHAT_LAG_S >= 10

    def test_no_chat_means_no_ratio(self) -> None:
        assert chat_ratio([], 0.0, 30.0, 600.0) is None
        with pytest.raises(DomainError):
            chat_ratio([1.0], 30.0, 10.0, 600.0)


class TestComments:
    def test_comments_are_kept_with_every_time_they_name(self) -> None:
        found = stamped_comments(
            [CommentText("12:34 cười xỉu, 1:00:00 nữa", 3), CommentText("hay quá")], 4000.0
        )
        assert found == (StampedComment((754.0, 3600.0), "12:34 cười xỉu, 1:00:00 nữa", 3),)

    def test_the_comments_about_a_region_most_liked_first(self) -> None:
        comments = [
            StampedComment((100.0,), "ngay đầu", 9),
            StampedComment((505.0,), "kinh thật =))", 1),
            StampedComment((520.0,), "đầu xuyên qua thuyền", 4),
            *[StampedComment((510.0,), f"spam {i}", 0) for i in range(10)],
        ]
        about = comments_about(comments, 500.0, 530.0)
        assert about[:2] == ("đầu xuyên qua thuyền", "kinh thật =))")
        assert len(about) == MAX_VIEWER_COMMENTS


class TestEvidence:
    def test_each_signal_becomes_one_plain_line(self) -> None:
        signals = {"chat_ratio": 4.62, "score.heatmap": 0.9}
        signals |= {"over_baseline_db": 15.2, "duration_s": 2}
        lines = audience_evidence(signals, ("đầu xuyên qua thuyền",))
        assert lines == (
            "chat gấp 4.6 lần nhịp trung bình của buổi live",
            "YouTube đánh dấu đây là đoạn được xem lại nhiều nhất (Most replayed)",
            "bình luận khán giả nhắc tới mốc này: đầu xuyên qua thuyền",
            "âm thanh to hơn nền 15 dB trong 2 s",
        )

    def test_nothing_known_is_nothing_said(self) -> None:
        assert audience_evidence({}, ()) == ()
