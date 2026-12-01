"""Settings saved in Studio reach the running engine without a restart (ADR 0004)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from tests.fakes import FakeClock, SequentialIds, chat_burst, make_stream
from tests.unit.test_bootstrap import example_config
from vicecut.adapters.tiktok.browser import PlaywrightTikTokPublisher
from vicecut.adapters.tiktok.dry_run import DryRunPublisher
from vicecut.adapters.youtube.ytdlp import YtDlpLiveDiscovery, ytdlp_extract
from vicecut.application.detect import MomentDetector
from vicecut.application.produce import ClipProducer
from vicecut.application.settings_runtime import SettingsHolder
from vicecut.bootstrap.config import load_config
from vicecut.bootstrap.container import Container
from vicecut.bootstrap.factories.live_parts import SettingsDetection, SettingsDiscovery
from vicecut.domain.app_settings import AppSettings, SensitivityPreset
from vicecut.domain.models import MomentCandidate, ProducedClip, TimeWindow
from vicecut.domain.scoring import ScoringConfig
from vicecut.domain.spike import SpikeConfig


def with_ai(settings: AppSettings, **values: object) -> AppSettings:
    return replace(settings, version=settings.version + 1, ai=replace(settings.ai, **values))


@pytest.fixture
def holder() -> SettingsHolder:
    h = SettingsHolder()
    h.replace(AppSettings())
    return h


@pytest.fixture
def container(tmp_path: Path, holder: SettingsHolder) -> Container:
    c = Container(load_config(example_config(tmp_path)))
    c.settings_provider = holder
    return c


def test_min_viral_score_applies_to_the_next_clip(
    container: Container, holder: SettingsHolder, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[int] = []

    def produce(self: ClipProducer, candidate: MomentCandidate) -> ProducedClip | None:
        seen.append(self._settings.min_viral_score)  # what this clip is judged against
        return None

    monkeypatch.setattr(ClipProducer, "produce", produce)
    candidate = MomentCandidate("m1", make_stream(), TimeWindow(0, 30), 0.8)
    container.producer.produce(candidate)
    holder.replace(with_ai(holder.current(), min_viral_score=9))
    container.producer.produce(candidate)
    assert seen == [6, 9]


def test_discovery_queries_apply_on_the_next_tick(
    holder: SettingsHolder, monkeypatch: pytest.MonkeyPatch
) -> None:
    used: list[tuple[str, ...]] = []
    monkeypatch.setattr(
        YtDlpLiveDiscovery, "discover", lambda self: used.append(self._settings.queries) or []
    )
    discovery = SettingsDiscovery(holder, ytdlp_extract)
    discovery.discover()
    current = holder.current()
    holder.replace(replace(current, discovery=replace(current.discovery, queries=("live gta",))))
    discovery.discover()
    holder.replace(replace(current, discovery=replace(current.discovery, enabled=False)))
    assert discovery.discover() == ()
    assert used[1] == ("live gta",) and used[0] != used[1]


def test_publish_mode_switches_the_publisher(container: Container, holder: SettingsHolder) -> None:
    router = container.publisher
    assert isinstance(router.current(), DryRunPublisher)  # type: ignore[attr-defined]  # PublisherRouter
    current = holder.current()
    holder.replace(replace(current, publishing=replace(current.publishing, mode="browser")))
    assert isinstance(router.current(), PlaywrightTikTokPublisher)  # type: ignore[attr-defined]


def test_running_session_keeps_its_spike_config_new_sessions_use_the_new_one(
    holder: SettingsHolder,
) -> None:
    detection = SettingsDetection(holder)
    reads: list[float] = []

    class Spy:
        def spike(self) -> SpikeConfig:
            config = detection.spike()
            reads.append(config.ratio_small_channel)
            return config

        def scoring(self) -> ScoringConfig:
            return detection.scoring()

    detector = MomentDetector(Spy(), SequentialIds("m"))
    messages = chat_burst(start=0.0, seconds=30, per_second=1)
    running = detector.detect(make_stream(viewers=2000), iter(messages))
    next(running, None)  # the session started with BALANCED knobs
    holder.replace(holder.current().with_preset(SensitivityPreset.AGGRESSIVE))
    list(running)  # the rest of the running session
    list(detector.detect(make_stream(viewers=2000), iter(messages)))  # a new session
    assert reads == [3.0, 2.4]
    assert detection.scoring().min_chat_score == 0.35  # scoring: read for every candidate


def test_live_limits_and_intervals_are_read_every_tick(
    container: Container, holder: SettingsHolder
) -> None:
    current = holder.current()
    holder.replace(replace(current, live=replace(current.live, poll_interval_s=60, max_sessions=2)))
    assert container.runner_settings().poll_interval_s == 60
    container.restart_recorder()
    assert container.recorder_settings.segment_s == current.live.segment_s
    assert FakeClock().now().tzinfo is not None
