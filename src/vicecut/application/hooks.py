"""Hook writers that need no external service, and the fallback composite (as for judges)."""

from __future__ import annotations

import logging

from vicecut.application.ports import HookRequest, HookWriter
from vicecut.domain.errors import ExternalServiceError, HookRejectedError, NoHookCandidateError
from vicecut.domain.hook_heuristics import QuoteHeuristic, quote_hook_text
from vicecut.domain.hook_policy import HookPolicy
from vicecut.domain.hooks import HookCandidate, HookDecision, HookKind
from vicecut.domain.transcript_lines import spoken_lines

log = logging.getLogger(__name__)
# No made-up story and no stock phrase: a friend sharing the clip ("{streamer}" may be used).
DEFAULT_TEMPLATE = "Xem đoạn này đi anh em =)))"


class HeuristicHookWriter:
    """Quotes the streamer's line just before the chat spike; with no usable transcript,
    falls back to a fixed template."""

    def __init__(
        self, heuristic: QuoteHeuristic, policy: HookPolicy, template: str = DEFAULT_TEMPLATE
    ) -> None:
        self._heuristic = heuristic
        self._policy = policy
        self._template = template

    def write(self, request: HookRequest) -> HookDecision:
        try:
            chosen = self._quote(request)
        except (NoHookCandidateError, HookRejectedError) as exc:
            log.info("heuristic hook uses the template: %s", exc)
            text = self._template.format(streamer=request.stream.channel.name)
            chosen = HookCandidate(text, HookKind.CREATIVE, reason="template")
        return HookDecision(chosen, (chosen,))

    def _quote(self, request: HookRequest) -> HookCandidate:
        lines = spoken_lines(request.transcript)
        line = self._heuristic.pick(lines, request.chat_lines, request.spike_offset_s)
        text = quote_hook_text(line.text, self._policy.max_chars)
        candidate = HookCandidate(
            text, HookKind.QUOTE, source_quote=line.text, reason="heuristic: line before spike"
        )
        return self._policy.check(candidate, request.transcript)


class FallbackHookWriter:
    """Asks ``primary``; when it fails (service down, nothing usable), asks ``fallback``."""

    def __init__(self, primary: HookWriter, fallback: HookWriter) -> None:
        self._primary = primary
        self._fallback = fallback

    def write(self, request: HookRequest) -> HookDecision:
        try:
            return self._primary.write(request)
        except (ExternalServiceError, NoHookCandidateError) as exc:
            log.warning("primary hook writer failed, using fallback: %s", exc)
            return self._fallback.write(request)
