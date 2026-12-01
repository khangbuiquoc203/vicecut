"""Use case: turn a stream of chat messages into scored moment candidates."""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Protocol

from vicecut.application.ports import IdFactory
from vicecut.domain.models import ChatLine, ChatMessage, LiveStream, MomentCandidate
from vicecut.domain.scoring import ScoringConfig, sample_messages, score_chat
from vicecut.domain.spike import ChatSpikeDetector, Spike, SpikeConfig

log = logging.getLogger(__name__)


class DetectionSource(Protocol):
    """Where the detector reads its knobs: the spike config once per session (a session keeps
    its ``ChatSpikeDetector``), the scoring config for every candidate."""

    def spike(self) -> SpikeConfig: ...

    def scoring(self) -> ScoringConfig: ...


@dataclass(frozen=True, slots=True)
class FixedDetection:
    spike_config: SpikeConfig = field(default_factory=SpikeConfig)
    scoring_config: ScoringConfig = field(default_factory=ScoringConfig)

    def spike(self) -> SpikeConfig:
        return self.spike_config

    def scoring(self) -> ScoringConfig:
        return self.scoring_config


class MomentDetector:
    """Feeds chat into a spike detector and emits candidates once the post-roll has elapsed.

    Emission waits until chat at ``spike.at + post_roll`` has been seen, so the score covers
    the whole reaction rather than only its first seconds.
    """

    def __init__(
        self, source: DetectionSource, ids: IdFactory, default_viewers: int = 1_000
    ) -> None:
        self._source = source
        self._ids = ids
        self._default_viewers = default_viewers

    def detect(
        self, stream: LiveStream, messages: Iterable[ChatMessage]
    ) -> Iterator[MomentCandidate]:
        config = self._source.spike()
        log.info(
            "detecting %s: burst ratio %.1f/%.1f, min %.1f msg/s, gap %.0f s",
            stream.video_id, config.ratio_small_channel, config.ratio_large_channel,
            config.min_burst_rate, config.debounce_s,
        )  # fmt: skip
        run = _DetectionRun(self, stream, config)
        for message in messages:
            yield from run.observe(message)
        yield from run.flush(now=float("inf"))

    def candidate(
        self, stream: LiveStream, spike: Spike, in_window: list[ChatMessage], config: SpikeConfig
    ) -> MomentCandidate | None:
        scoring = self._source.scoring()
        window = spike.window(config)
        score = score_chat(spike, in_window, scoring)
        if not score.passes(scoring):
            return None
        sample = sample_messages(in_window, scoring.sample_size)
        return MomentCandidate(
            id=self._ids.new_id(),
            stream=stream,
            window=window,
            chat_score=score.value,
            signals={**score.breakdown, "spike_ratio": round(spike.ratio, 3)},
            chat_sample=tuple(m.text for m in sample),
            spike_offset_s=spike.at - window.start,
            chat_lines=tuple(ChatLine(m.t - window.start, m.author, m.text) for m in sample),
        )

    def viewers(self, stream: LiveStream) -> int:
        return stream.concurrent_viewers or self._default_viewers


class _DetectionRun:
    """One stream's detection state; the spike config is fixed for the whole run."""

    def __init__(self, detector: MomentDetector, stream: LiveStream, config: SpikeConfig) -> None:
        self._detector = detector
        self._stream = stream
        self._config = config
        self._spikes = ChatSpikeDetector(config, detector.viewers(stream))
        self._history: deque[ChatMessage] = deque()
        self._pending: list[Spike] = []

    def observe(self, message: ChatMessage) -> Iterator[MomentCandidate]:
        self._history.append(message)
        keep_from = message.t - self._config.baseline_window_s
        while self._history and self._history[0].t < keep_from:
            self._history.popleft()
        spike = self._spikes.observe(message.t)
        if spike is not None:
            self._pending.append(spike)
        yield from self.flush(now=message.t)

    def flush(self, now: float) -> Iterator[MomentCandidate]:
        ready = [s for s in self._pending if now >= s.at + self._config.post_roll_s]
        for spike in ready:
            self._pending.remove(spike)
            window = spike.window(self._config)
            in_window = [m for m in self._history if window.start <= m.t <= window.end]
            candidate = self._detector.candidate(self._stream, spike, in_window, self._config)
            if candidate is not None:
                yield candidate
