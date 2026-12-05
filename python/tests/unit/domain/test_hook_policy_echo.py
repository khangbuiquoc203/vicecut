"""A hook must be more than one viewer's message, and must have words."""

from __future__ import annotations

import pytest

from vicecut.domain.errors import HookRejectedError
from vicecut.domain.hook_policy import HookPolicy, echoes_one_viewer
from vicecut.domain.hooks import HookCandidate, HookKind
from vicecut.domain.models import Transcript

CHAT = ["kéo lên", "khối phân lớn", "Fight club à"]


@pytest.mark.parametrize("hook", ["Khối phân lớn!", "Khối phân lớn thật mà"])
def test_one_viewers_message_is_not_a_hook(hook: str) -> None:
    assert echoes_one_viewer(hook, CHAT)


@pytest.mark.parametrize("hook", ["Fight club bắt đầu", "Đấm nhau rồi đấy", ""])
def test_a_hook_of_its_own_is_fine(hook: str) -> None:
    assert not echoes_one_viewer(hook, CHAT)


def test_what_many_viewers_said_can_be_the_hook() -> None:
    assert not echoes_one_viewer("Thần trùng", ["thần trùng", "Thần trùng cmnr", "thần trùng"])


def test_a_hook_without_words_is_rejected() -> None:
    with pytest.raises(HookRejectedError, match="no words"):
        HookPolicy().check(HookCandidate(":))))", HookKind.CREATIVE), Transcript((), "vi"))
