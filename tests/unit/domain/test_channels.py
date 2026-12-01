from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.app_settings import SensitivityPreset
from vicecut.domain.channels import (
    CHANNEL_TRANSITIONS,
    ChannelCommand,
    ChannelOverrides,
    ChannelStats,
    ChannelStatus,
    ChannelTransitionError,
    FollowedChannel,
    parse_channel_ref,
)
from vicecut.domain.errors import DomainError
from vicecut.domain.models import Channel, LayoutKind

ADDED = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
CHANNEL = Channel("UC1", "@dotest", "Độ Test")


def make(status: ChannelStatus = ChannelStatus.FOLLOWING, priority: int = 3) -> FollowedChannel:
    return FollowedChannel(
        id="c1", channel=CHANNEL, status=status, added_at=ADDED, priority=priority
    )


class TestInvariants:
    def test_defaults(self) -> None:
        channel = make()
        assert channel.priority == 3
        assert channel.overrides == ChannelOverrides()
        assert channel.stats_cache == ChannelStats()
        assert channel.is_followed

    @pytest.mark.parametrize("priority", [0, 6])
    def test_priority_is_1_to_5(self, priority: int) -> None:
        with pytest.raises(DomainError):
            make(priority=priority)

    def test_id_required(self) -> None:
        with pytest.raises(DomainError):
            FollowedChannel(id=" ", channel=CHANNEL, status=ChannelStatus.SUGGESTED, added_at=ADDED)

    def test_added_at_must_be_timezone_aware(self) -> None:
        with pytest.raises(DomainError):
            FollowedChannel(
                id="c1",
                channel=CHANNEL,
                status=ChannelStatus.FOLLOWING,
                added_at=datetime(2026, 1, 1),
            )

    def test_reprioritize_and_override(self) -> None:
        overrides = ChannelOverrides(auto_publish=True, sensitivity=SensitivityPreset.CAUTIOUS)
        channel = make().with_priority(5).with_overrides(overrides)
        assert channel.priority == 5
        assert channel.overrides.sensitivity is SensitivityPreset.CAUTIOUS
        with pytest.raises(DomainError):
            channel.with_priority(9)

    def test_stats_cache_refresh(self) -> None:
        stats = ChannelStats(clips_7d=4, avg_score=7.5, approval_rate=0.75)
        assert make().with_stats(stats).stats_cache == stats


class TestOverrides:
    def test_none_means_global_default(self) -> None:
        overrides = ChannelOverrides()
        fields = (
            overrides.auto_publish,
            overrides.hashtags,
            overrides.credit_name,
            overrides.forced_layout,
            overrides.sensitivity,
        )
        assert all(value is None for value in fields)

    def test_valid_overrides(self) -> None:
        overrides = ChannelOverrides(
            auto_publish=False,
            hashtags=("#gta", "#dotest"),
            credit_name="Anh Ba Gaming",
            forced_layout=LayoutKind.CENTER_CROP,
        )
        assert overrides.hashtags == ("#gta", "#dotest")

    @pytest.mark.parametrize("hashtags", [("gta",), ("#",), ("#two words",)])
    def test_hashtags_must_be_tags(self, hashtags: tuple[str, ...]) -> None:
        with pytest.raises(DomainError):
            ChannelOverrides(hashtags=hashtags)

    def test_credit_name_not_blank(self) -> None:
        with pytest.raises(DomainError):
            ChannelOverrides(credit_name="  ")


class TestStats:
    @pytest.mark.parametrize(
        "build",
        [
            lambda: ChannelStats(clips_7d=-1),
            lambda: ChannelStats(avg_score=11),
            lambda: ChannelStats(approval_rate=1.5),
        ],
    )
    def test_invalid_stats(self, build: Callable[[], ChannelStats]) -> None:
        with pytest.raises(DomainError):
            build()


class TestTransitions:
    def test_suggested_channel_can_be_followed(self) -> None:
        assert make(ChannelStatus.SUGGESTED).follow().status is ChannelStatus.FOLLOWING

    def test_pause_and_resume(self) -> None:
        paused = make().pause()
        assert paused.status is ChannelStatus.PAUSED
        assert not paused.is_followed
        assert paused.follow().status is ChannelStatus.FOLLOWING

    def test_ignore_only_suggestions(self) -> None:
        assert make(ChannelStatus.SUGGESTED).ignore().status is ChannelStatus.IGNORED
        with pytest.raises(ChannelTransitionError):
            make().ignore()

    def test_ignored_channel_can_be_suggested_again(self) -> None:
        assert make(ChannelStatus.IGNORED).suggest().status is ChannelStatus.SUGGESTED

    def test_blocked_channel_is_never_suggested(self) -> None:
        blocked = make(ChannelStatus.SUGGESTED).block()
        with pytest.raises(ChannelTransitionError):
            blocked.suggest()

    def test_blocked_channel_can_be_followed_explicitly(self) -> None:
        assert make(ChannelStatus.BLOCKED).follow().status is ChannelStatus.FOLLOWING

    def test_follow_twice_is_an_error(self) -> None:
        with pytest.raises(ChannelTransitionError):
            make().follow()


COMMANDS: dict[ChannelCommand, Callable[[FollowedChannel], FollowedChannel]] = {
    ChannelCommand.FOLLOW: FollowedChannel.follow,
    ChannelCommand.PAUSE: FollowedChannel.pause,
    ChannelCommand.IGNORE: FollowedChannel.ignore,
    ChannelCommand.BLOCK: FollowedChannel.block,
    ChannelCommand.SUGGEST: FollowedChannel.suggest,
}


def test_every_command_has_a_method() -> None:
    assert set(COMMANDS) == set(ChannelCommand)


@given(
    st.sampled_from(list(ChannelStatus)),
    st.lists(st.sampled_from(list(ChannelCommand)), max_size=30),
)
def test_random_command_sequences_follow_the_table(
    start: ChannelStatus, commands: list[ChannelCommand]
) -> None:
    channel = make(start)
    for command in commands:
        expected = CHANNEL_TRANSITIONS.get((channel.status, command))
        if expected is None:
            before = channel
            with pytest.raises(ChannelTransitionError):
                COMMANDS[command](channel)
            assert channel == before
            continue
        nxt = COMMANDS[command](channel)
        assert nxt.status is expected
        assert (nxt.id, nxt.channel, nxt.priority) == (
            channel.id,
            channel.channel,
            channel.priority,
        )
        channel = nxt


class TestChannelRef:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("@dotest", ("@dotest", "@dotest")),
            ("  dotest ", ("@dotest", "@dotest")),
            ("https://www.youtube.com/@dotest", ("@dotest", "@dotest")),
            ("youtube.com/@do.test_1/live", ("@do.test_1", "@do.test_1")),
            ("https://m.youtube.com/@dotest/streams?x=1", ("@dotest", "@dotest")),
            (
                "https://www.youtube.com/channel/UC1234567890123456789012",
                ("UC1234567890123456789012",) * 2,
            ),
            ("UC1234567890123456789012", ("UC1234567890123456789012",) * 2),
        ],
    )
    def test_accepts_handles_urls_and_ids(self, text: str, expected: tuple[str, str]) -> None:
        ref = parse_channel_ref(text)
        assert (ref.channel_id, ref.handle) == expected

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "@a",
            "two words",
            "https://evil.example/@dotest",
            "https://www.youtube.com/watch?v=x",
        ],
    )
    def test_rejects_anything_else(self, text: str) -> None:
        with pytest.raises(DomainError):
            parse_channel_ref(text)
