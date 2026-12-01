"""House rules seen in real hooks (2026-11-28): no chat codes, no word said over and over, a quote
in quotation marks, and a laugh kept apart from the last word."""

from __future__ import annotations

import pytest

from vicecut.domain.errors import HookRejectedError
from vicecut.domain.hook_policy import HookPolicy
from vicecut.domain.hooks import HookCandidate, HookKind
from vicecut.domain.models import Transcript, Word

SAID = "đấy đấy đấy đấy đấy con bạn thằng kia đi cái xe cù tê"
TRANSCRIPT = Transcript(
    tuple(Word(w, i * 0.3, i * 0.3 + 0.25) for i, w in enumerate(SAID.split())), "vi"
)


def creative(text: str) -> str:
    return HookPolicy().check(HookCandidate(text, HookKind.CREATIVE), TRANSCRIPT).text


def quote(text: str, source: str) -> str:
    candidate = HookCandidate(text, HookKind.QUOTE, source_quote=source)
    return HookPolicy().check(candidate, TRANSCRIPT).text


@pytest.mark.parametrize("hook", ["K2 liên tục ét o ét", "Gào to no1 hai2 =)))"])
def test_a_chat_code_is_not_a_hook(hook: str) -> None:
    with pytest.raises(HookRejectedError, match="chat code"):
        creative(hook)


def test_numbers_of_their_own_are_fine() -> None:
    assert creative("5 sao truy nã trong 10 giây") == "5 sao truy nã trong 10 giây"


def test_a_word_said_over_and_over_is_not_a_hook() -> None:
    with pytest.raises(HookRejectedError, match="repeats"):
        quote('"Đấy, đấy, đấy, đấy, đấy"', "đấy đấy đấy đấy đấy")


def test_a_quote_without_quotation_marks_gets_them() -> None:
    hook = quote("Con bạn thằng kia đi cái xe cù tê", "con bạn thằng kia đi cái xe cù tê")
    assert hook == '"Con bạn thằng kia đi cái xe cù tê"'


def test_the_laugh_or_emoji_stays_outside_the_added_quotation_marks() -> None:
    assert quote("Đi cái xe cù tê =)))", "đi cái xe cù tê") == '"Đi cái xe cù tê" =)))'
    assert quote("Đi cái xe cù tê💀", "đi cái xe cù tê") == '"Đi cái xe cù tê" 💀'


def test_a_laugh_is_kept_apart_from_the_last_word() -> None:
    assert creative("Lái xe như báo=)))") == "Lái xe như báo =)))"
    assert quote('"Đi cái xe cù tê"=)))', "đi cái xe cù tê") == '"Đi cái xe cù tê" =)))'
