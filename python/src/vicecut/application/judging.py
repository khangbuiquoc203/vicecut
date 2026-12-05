"""Judges that need no external service, and a composite that falls back to them."""

from __future__ import annotations

import logging

from vicecut.application.ports import JudgeInput, MomentJudge
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import Verdict

log = logging.getLogger(__name__)


class HeuristicJudge:
    """Scores from chat alone. Used when no LLM is configured or the LLM is down. The hook
    is written later by the hook writer (whose own fallback needs no LLM either)."""

    def judge(self, request: JudgeInput) -> Verdict:
        return Verdict(
            viral_score=round(request.chat_score * 10),
            hook="",
            caption=request.stream.title[:150],
            hashtags=(),
            category="chat_spike",
            reason="heuristic: chat score only",
        )


class FallbackJudge:
    """Asks ``primary``; on an external failure, asks ``fallback`` instead."""

    def __init__(self, primary: MomentJudge, fallback: MomentJudge) -> None:
        self._primary = primary
        self._fallback = fallback

    def judge(self, request: JudgeInput) -> Verdict:
        try:
            return self._primary.judge(request)
        except ExternalServiceError as exc:
            log.warning("primary judge failed, using fallback: %s", exc)
            return self._fallback.judge(request)
