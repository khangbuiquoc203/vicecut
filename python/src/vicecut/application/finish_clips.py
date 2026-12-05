"""The last part of a scan: the best rated clips are finished and rendered, one step at a time.

Each step runs for every kept clip before the next step starts (full-quality copies, speech
recognition, the AI review of the subtitles, the hooks, the encodes): an AI model a step needs is
loaded once instead of once per clip, since two models do not fit in the GPU next to Whisper.
Inside a step, the clips that wait on the AI run several at once (``Workers.ai``); Whisper takes
them one at a time, and two encodes run together.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial

from vicecut.application.parallel import in_completion_order, in_parallel
from vicecut.application.ports.moments import PreparedClip, RegionProducer
from vicecut.application.progress import RENDERING, ProgressSink
from vicecut.domain.clip_appeal import clip_appeal
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import ProducedClip

POOL_FACTOR = 1.5  # clips whose picture is looked at, per clip kept (about 10 s each)
ENCODES_AT_ONCE = 2  # the GPU encoder and the CPU filters keep two renders busy


@dataclass(frozen=True, slots=True)
class Workers:
    downloads: int = 2  # full-quality copies fetched at once
    ai: int = 1  # clips whose AI step runs at once (``ai.llm_parallel``)


class ClipFinisher:
    def __init__(self, producer: RegionProducer) -> None:
        self._producer = producer

    def render_best(
        self, prepared: list[PreparedClip], max_clips: int, workers: Workers, progress: ProgressSink
    ) -> list[ProducedClip]:
        best = self._chosen(prepared, max_clips, workers.ai, progress)
        progress.set_total((RENDERING,), len(best))
        sharp = self._sharp_copies(best, workers.downloads, progress)
        ready = self._finished(sharp, workers.ai, progress)
        progress.update(detail="Rendering the vertical clips")
        rendered = in_parallel(ready, self._rendered, ENCODES_AT_ONCE)
        produced = [clip for clip in rendered if clip is not None]
        progress.complete(RENDERING)
        progress.note(f"{len(produced)} clip(s) made from {len(prepared)} rated region(s)")
        return produced

    def _chosen(
        self, prepared: list[PreparedClip], max_clips: int, workers: int, progress: ProgressSink
    ) -> list[PreparedClip]:
        """The best ``max_clips`` that show the game. The AI's rating (the clips at its bar first,
        then the score, then how strongly the audience reacted) picks 1.5 times as many to look at;
        among those that show the game, how much happens on screen weighs in (``clip_appeal``).
        Clips under the bar fill up to the number asked for (each says so in the log), so a harsh
        rating still gives clips to review. The webcam is looked for in every rated clip first."""
        ranked = sorted(
            prepared,
            key=lambda p: (p.meets_bar, p.verdict.viral_score, p.candidate.chat_score),
            reverse=True,
        )
        webcam = self._producer.find_webcam(ranked) if ranked else None
        wanted = math.ceil(max_clips * POOL_FACTOR)
        shown, looked_at = self._showing_the_game(ranked, wanted, workers, progress)
        by_appeal = sorted(shown, key=_appeal, reverse=True)
        best = by_appeal[:max_clips]
        for item in [*by_appeal[max_clips:], *ranked[looked_at:]]:
            self._producer.discard(item, _left_out(item, max_clips))
        for item in best:
            if not item.meets_bar:
                progress.note(
                    f"Kept a clip under the AI's bar (score {item.verdict.viral_score}) to reach "
                    f"{max_clips}: {item.verdict.reason}"
                )
        return [replace(item, webcam=webcam) for item in best]

    def _showing_the_game(
        self, ranked: list[PreparedClip], wanted: int, workers: int, progress: ProgressSink
    ) -> tuple[list[PreparedClip], int]:
        """The first ``wanted`` whose picture is the game, and how many clips were looked at
        (a clip of another game is dropped by the check and the next one takes its place). The
        checks run several at once, in rounds of the clips still missing."""
        if ranked:
            progress.update(detail="Checking the picture of the best clips")
        shown: list[PreparedClip] = []
        looked_at = 0
        while len(shown) < wanted and looked_at < len(ranked):
            batch = ranked[looked_at : looked_at + wanted - len(shown)]
            looked_at += len(batch)
            checked = in_parallel(batch, self._producer.check_picture, workers)
            shown += [item for item in checked if item is not None]
        if looked_at:
            self._producer.release_picture_model()
        return shown, looked_at

    def _sharp_copies(
        self, best: list[PreparedClip], workers: int, progress: ProgressSink
    ) -> list[PreparedClip]:
        """The chosen clips in full quality, downloaded together before any is finished."""
        if best:
            progress.enter(RENDERING, "Downloading the chosen clips in full quality")
        sharp: dict[str, PreparedClip] = {}
        for item, outcome in in_completion_order(best, self._sharpened, workers):
            if isinstance(outcome, ExternalServiceError):
                progress.note(
                    f"Full-quality download failed ({str(outcome)[:80]}): rendering the small copy"
                )
            sharp[item.candidate.id] = (
                item if isinstance(outcome, ExternalServiceError) else outcome
            )
        return [sharp[item.candidate.id] for item in best]

    def _finished(
        self, items: list[PreparedClip], workers: int, progress: ProgressSink
    ) -> list[PreparedClip]:
        """Each step for every clip before the next step: the AI model a step needs is loaded
        once instead of once per clip (two models do not fit in the GPU next to Whisper). Whisper
        takes the clips one at a time; the language model several at once."""
        steps = (
            ("Writing the subtitles", self._producer.transcribe_final, 1),
            ("Checking the subtitles with the AI", self._producer.review_subtitles, workers),
            ("Writing the hooks", self._producer.write_hook, workers),
        )
        for detail, step, at_once in steps:
            progress.update(detail=detail)
            done = in_parallel(items, partial(self._attempt, step), at_once)
            items = [item for item in done if item is not None]
        return items

    def _rendered(self, item: PreparedClip) -> ProducedClip | None:
        try:
            return self._producer.render_prepared(item)
        except ExternalServiceError as exc:
            self._producer.discard(item, f"rendering failed: {str(exc)[:150]}")
            return None

    def _attempt(
        self, step: Callable[[PreparedClip], PreparedClip], item: PreparedClip
    ) -> PreparedClip | None:
        try:
            return step(item)
        except ExternalServiceError as exc:
            self._producer.discard(item, f"rendering failed: {str(exc)[:150]}")
            return None

    def _sharpened(self, item: PreparedClip) -> PreparedClip | ExternalServiceError:
        try:
            return self._producer.sharpen(item)
        except ExternalServiceError as exc:
            return exc


def _appeal(item: PreparedClip) -> tuple[float, float]:
    return clip_appeal(item.verdict.viral_score, item.action), item.candidate.chat_score


def _left_out(item: PreparedClip, max_clips: int) -> str:
    seen = "" if item.action is None else f", action on screen {item.action}/10"
    return f"not among the best {max_clips} clips (AI score {item.verdict.viral_score}{seen})"
