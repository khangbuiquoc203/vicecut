from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.clips import (
    CLIP_TRANSITIONS,
    MAX_CAPTION_LENGTH,
    MAX_HASHTAGS,
    Clip,
    ClipCommand,
    ClipCopy,
    ClipStatus,
    ClipTransitionError,
    ClipVersion,
    Trim,
)
from vicecut.domain.errors import DomainError
from vicecut.domain.models import LayoutKind, Verdict

NOW = datetime(2026, 11, 21, 14, 2, tzinfo=UTC)
VERDICT = Verdict(8, "Pha cứu thua", "Không ai ngờ…", ("#gaming",), "gaming", "chat bùng nổ")


def version(n: int = 1, layout: LayoutKind = LayoutKind.FACECAM_STACK) -> ClipVersion:
    return ClipVersion(
        n=n,
        path=Path(f"data/clips/c1/v{n}.mp4"),
        layout=layout,
        hook="Pha cứu thua",
        trim=Trim(),
        duration=45.0,
        created_at=NOW,
    )


def detected() -> Clip:
    return Clip(id="c1", moment_id="m1")


def rendered() -> Clip:
    return detected().add_version(version())


def pending() -> Clip:
    return rendered().send_to_review()


def scheduled() -> Clip:
    return pending().approve().schedule()


def published() -> Clip:
    return scheduled().start_publishing().mark_published()


class TestClipVersion:
    def test_valid(self) -> None:
        assert version().trim == Trim(0.0, 0.0)

    @pytest.mark.parametrize(
        "build",
        [
            lambda: ClipVersion(0, Path("v.mp4"), LayoutKind.CENTER_CROP, "", Trim(), 30.0, NOW),
            lambda: ClipVersion(1, Path("v.mp4"), LayoutKind.CENTER_CROP, "", Trim(), 0.0, NOW),
            lambda: ClipVersion(
                1, Path("v.mp4"), LayoutKind.CENTER_CROP, "", Trim(), 30.0, datetime(2026, 1, 1)
            ),
            lambda: Trim(head_s=-1.0),
            lambda: Trim(tail_s=-0.5),
        ],
    )
    def test_invalid(self, build: Callable[[], object]) -> None:
        with pytest.raises(DomainError):
            build()


class TestClipInvariants:
    def test_new_clip_is_detected(self) -> None:
        clip = detected()
        assert clip.status is ClipStatus.DETECTED
        assert clip.versions == ()
        assert clip.next_version_n == 1

    def test_ids_required(self) -> None:
        with pytest.raises(DomainError):
            Clip(id="", moment_id="m1")

    def test_versions_must_be_numbered_in_order(self) -> None:
        with pytest.raises(DomainError):
            Clip(id="c1", moment_id="m1", status=ClipStatus.RENDERED, versions=(version(2),))

    def test_rendered_clip_needs_a_version(self) -> None:
        with pytest.raises(DomainError):
            Clip(id="c1", moment_id="m1", status=ClipStatus.RENDERED)

    def test_current_version_requires_a_render(self) -> None:
        with pytest.raises(DomainError):
            _ = detected().current_version

    def test_failed_clip_needs_a_reason(self) -> None:
        with pytest.raises(DomainError):
            scheduled().start_publishing().mark_failed(" ")


class TestVersions:
    def test_first_render_moves_to_rendered(self) -> None:
        clip = rendered()
        assert clip.status is ClipStatus.RENDERED
        assert clip.current_version.n == 1

    def test_rerender_keeps_old_versions(self) -> None:
        clip = pending().request_rerender()
        assert clip.status is ClipStatus.RENDERED
        clip = clip.add_version(version(2, LayoutKind.CENTER_CROP))
        assert [v.n for v in clip.versions] == [1, 2]
        assert clip.current_version.layout is LayoutKind.CENTER_CROP
        assert clip.next_version_n == 3

    def test_version_number_must_be_next(self) -> None:
        with pytest.raises(DomainError):
            rendered().add_version(version(1))

    def test_cannot_add_version_once_approved(self) -> None:
        with pytest.raises(ClipTransitionError):
            pending().approve().add_version(version(2))


class TestReviewAndPublishing:
    def test_auto_approve_for_trusted_channel(self) -> None:
        assert rendered().auto_approve().status is ClipStatus.APPROVED

    def test_auto_reject(self) -> None:
        clip = detected().reject_auto("chat score 0.30 < 0.45")
        assert clip.status is ClipStatus.REJECTED_AUTO
        assert clip.status_reason == "chat score 0.30 < 0.45"

    def test_user_reject(self) -> None:
        clip = pending().reject("không vui")
        assert clip.status is ClipStatus.REJECTED
        assert clip.status_reason == "không vui"

    def test_full_publishing_flow(self) -> None:
        assert published().status is ClipStatus.PUBLISHED

    def test_cancel_schedule_returns_to_approved(self) -> None:
        assert scheduled().cancel_schedule().status is ClipStatus.APPROVED

    def test_failed_publication_can_be_retried(self) -> None:
        failed = scheduled().start_publishing().mark_failed("captcha")
        assert failed.status is ClipStatus.FAILED
        assert failed.status_reason == "captcha"
        retried = failed.retry()
        assert retried.status is ClipStatus.SCHEDULED
        assert retried.status_reason == ""

    def test_cannot_approve_before_render(self) -> None:
        with pytest.raises(ClipTransitionError):
            detected().approve()

    def test_allowed_commands(self) -> None:
        assert pending().allowed_commands() == frozenset(
            {
                ClipCommand.APPROVE,
                ClipCommand.REJECT,
                ClipCommand.REQUEST_RERENDER,
                ClipCommand.EDIT_COPY,
            }
        )
        assert published().allowed_commands() == frozenset()


class TestCopy:
    def test_verdict_seeds_the_copy(self) -> None:
        clip = detected().record_verdict(VERDICT)
        assert clip.verdict == VERDICT
        assert clip.copy == ClipCopy(VERDICT.caption, VERDICT.hashtags)
        assert clip.status is ClipStatus.DETECTED

    def test_verdict_only_while_detected(self) -> None:
        with pytest.raises(ClipTransitionError):
            rendered().record_verdict(VERDICT)

    def test_edit_copy_before_publishing(self) -> None:
        copy = ClipCopy("Caption mới", ("#vn",))
        assert pending().edit_copy(copy).copy == copy
        assert scheduled().edit_copy(copy).status is ClipStatus.SCHEDULED

    def test_copy_limits(self) -> None:
        ClipCopy("x" * MAX_CAPTION_LENGTH, tuple(f"#t{i}" for i in range(MAX_HASHTAGS)))
        for caption, tags in (
            ("x" * (MAX_CAPTION_LENGTH + 1), ()),
            ("ok", tuple(f"#t{i}" for i in range(MAX_HASHTAGS + 1))),
            ("ok", ("gaming",)),
            ("ok", ("#",)),
            ("ok", ("#two words",)),
        ):
            with pytest.raises(DomainError):
                ClipCopy(caption, tags)

    def test_published_copy_is_locked(self) -> None:
        with pytest.raises(ClipTransitionError):
            published().edit_copy(ClipCopy("x", ()))


COMMANDS: dict[ClipCommand, Callable[[Clip], Clip]] = {
    ClipCommand.RECORD_VERDICT: lambda c: c.record_verdict(VERDICT),
    ClipCommand.REJECT_AUTO: lambda c: c.reject_auto("low score"),
    ClipCommand.ADD_VERSION: lambda c: c.add_version(version(c.next_version_n)),
    ClipCommand.SEND_TO_REVIEW: Clip.send_to_review,
    ClipCommand.AUTO_APPROVE: Clip.auto_approve,
    ClipCommand.APPROVE: Clip.approve,
    ClipCommand.REJECT: lambda c: c.reject("meh"),
    ClipCommand.REOPEN: Clip.reopen,
    ClipCommand.REQUEST_RERENDER: Clip.request_rerender,
    ClipCommand.SCHEDULE: Clip.schedule,
    ClipCommand.CANCEL_SCHEDULE: Clip.cancel_schedule,
    ClipCommand.START_PUBLISHING: Clip.start_publishing,
    ClipCommand.MARK_PUBLISHED: Clip.mark_published,
    ClipCommand.MARK_FAILED: lambda c: c.mark_failed("upload error"),
    ClipCommand.RETRY: Clip.retry,
    ClipCommand.EDIT_COPY: lambda c: c.edit_copy(ClipCopy("caption", ("#a",))),
}

TERMINAL = {ClipStatus.PUBLISHED, ClipStatus.REJECTED_AUTO}


def test_every_command_has_a_method() -> None:
    assert set(COMMANDS) == set(ClipCommand)


def test_section_5_2_edges_are_exactly_the_status_changes() -> None:
    edges = {(src, dst) for (src, _), dst in CLIP_TRANSITIONS.items() if src is not dst}
    s = ClipStatus
    assert edges == {
        (s.DETECTED, s.REJECTED_AUTO),
        (s.DETECTED, s.RENDERED),
        (s.RENDERED, s.PENDING_REVIEW),
        (s.RENDERED, s.APPROVED),
        (s.PENDING_REVIEW, s.APPROVED),
        (s.PENDING_REVIEW, s.REJECTED),
        (s.REJECTED, s.PENDING_REVIEW),  # the user undoes a rejection
        (s.PENDING_REVIEW, s.RENDERED),
        (s.APPROVED, s.SCHEDULED),
        (s.SCHEDULED, s.PUBLISHING),
        (s.PUBLISHING, s.PUBLISHED),
        (s.PUBLISHING, s.FAILED),
        (s.FAILED, s.SCHEDULED),
        (s.SCHEDULED, s.APPROVED),
    }


@given(st.lists(st.sampled_from(list(ClipCommand)), max_size=40))
def test_random_command_sequences_follow_the_table(commands: list[ClipCommand]) -> None:
    clip = detected()
    for command in commands:
        expected = CLIP_TRANSITIONS.get((clip.status, command))
        if expected is None:
            before = clip
            with pytest.raises(ClipTransitionError):
                COMMANDS[command](clip)
            assert clip == before
            continue
        assert clip.status is not ClipStatus.PUBLISHED
        old_versions = clip.versions
        clip = COMMANDS[command](clip)
        assert clip.status is expected
        assert clip.versions[: len(old_versions)] == old_versions
        assert [v.n for v in clip.versions] == list(range(1, len(clip.versions) + 1))


@given(st.lists(st.sampled_from(list(ClipCommand)), max_size=10))
def test_terminal_statuses_accept_no_status_change(commands: list[ClipCommand]) -> None:
    for start in (published(), detected().reject_auto("x")):
        for command in commands:
            try:
                after = COMMANDS[command](start)
            except ClipTransitionError:
                continue
            assert start.status in TERMINAL
            assert after.status is start.status


def test_a_rejected_clip_can_go_back_to_review() -> None:
    clip = pending().reject("không vui").reopen()
    assert clip.status is ClipStatus.PENDING_REVIEW and clip.status_reason == ""
