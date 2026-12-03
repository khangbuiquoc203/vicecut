"""The invented content of demo mode (streamers, clips, why the AI picked them, live streams) and
the functions that put it in the demo database. No real person or channel."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from vicecut.adapters.storage.sqlite import SqliteStore
from vicecut.adapters.storage.sqlite.channel_store import SqliteChannelRepository
from vicecut.adapters.system import UuidFactory
from vicecut.bootstrap.factories.demo_media import make_demo_clip
from vicecut.domain.channels import ChannelStatus, FollowedChannel
from vicecut.domain.models import (
    Channel,
    LayoutKind,
    LiveStream,
    MomentCandidate,
    RenderedClip,
    TimeWindow,
    Verdict,
)

# Invented streamers and moments (no real person or channel).
SAMPLES = (
    ("Mèo Lười Gaming", '"Ủa xe tôi đâu rồi"', 8, "Xe bay lên trời giữa phố =)))"),
    ("Tí Tởn TV", "POV: 10 năm lái xe chưa đâm ai", 7, "Nói một đằng làm một nẻo 🤣"),
    ("Bé Dâu Chơi Game", '"Tôi bấm nhầm nút nhảy anh em ạ"', 9, "Pha tự sát để đời"),
    ("Anh Ba Gaming", '"Người yêu tôi là cái bàn phím"', 6, "FA lâu năm tâm sự"),
    ("Mèo Lười Gaming", "Khi donate 50 đồng mà streamer cảm động", 7, "Tình cảm vô giá 😭"),
    ("Tí Tởn TV", '"Tui hông sợ đâu mà"', 8, "Game kinh dị lúc nửa đêm"),
)
# Why the AI picked each sample, as the judge writes it (in Vietnamese, like the real reasons).
REASONS = (
    "Chat bùng nổ gấp 9 lần khi chiếc xe bay lên nóc nhà; tiếng hét của streamer làm hook.",
    "Câu nói tự tin ngay trước cú va chạm tạo cú twist; khán giả spam =))) suốt 20 giây.",
    "Bấm nhầm nút nhảy giữa nhiệm vụ, phản ứng thật và hài; người chưa xem live vẫn hiểu.",
    "Câu than thở dễ trích dẫn; mốc thời gian này được nhắc nhiều nhất trong bình luận.",
    "Khoảnh khắc cảm động, chat đồng loạt thả tim; hợp với người xem thích nội dung nhẹ nhàng.",
    "Tiếng hét giữa đêm trong game kinh dị, âm lượng vọt lên; đoạn được tua lại nhiều nhất.",
)
HASHTAGS = ("#vicecity", "#streamerviet")
LIVE_NOW = (
    ("Mèo Lười Gaming", "Hôm nay leo rank, ai vào xem đi", 2400),
    ("Cô Ba Review", "Hỏi đáp cùng chị Ba", 860),
)
SUGGESTED = (
    ("Sóc Nâu Plays", "Live with 1,250 viewers: Đêm khuya chơi game kinh dị"),
    ("Chú Tư Bình Luận", "Live with 640 viewers: Bình luận trận chung kết"),
)


def seed_channels(repository: SqliteChannelRepository, now: datetime, ids: UuidFactory) -> None:
    followed = dict.fromkeys(name for name, *_ in SAMPLES)  # unique, in order
    for i, name in enumerate(followed):
        channel = Channel(f"UCdemo{i}", f"@demo{i}", name)
        repository.save(FollowedChannel(ids.new_id(), channel, ChannelStatus.FOLLOWING, now))
    for i, (name, note) in enumerate(SUGGESTED):
        channel = Channel(f"UCsuggest{i}", f"@suggest{i}", name, auto_discovered=True)
        status = ChannelStatus.SUGGESTED
        repository.save(FollowedChannel(ids.new_id(), channel, status, now, note=note))


def seed_clips(store: SqliteStore, clips_dir: Path | None) -> None:
    """The sample clips; ``clips_dir`` holds their videos (None: clips without a video file)."""
    for i, (channel, hook, score, caption) in enumerate(SAMPLES):
        stream = LiveStream(
            f"demo{i}", Channel(f"UCdemo{i}", f"@demo{i}", channel), "Demo live", False
        )
        moment = MomentCandidate(
            f"demo-clip-{i + 1}", stream, TimeWindow(60.0 * i, 60.0 * i + 45), 0.6 + i * 0.05
        )
        store.save_moment(moment)
        video = (clips_dir or Path()) / f"demo-clip-{i + 1}.mp4"
        if clips_dir is not None:
            make_demo_clip(video, i, hook, channel)
        clip = RenderedClip(moment.id, video, 45.0, LayoutKind.BLUR_BACKGROUND)
        verdict = Verdict(score, hook, caption, HASHTAGS, "funny", REASONS[i])
        store.save_clip(clip, verdict)
