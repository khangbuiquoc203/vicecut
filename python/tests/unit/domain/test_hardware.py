import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

import vicecut
from vicecut.domain.errors import DomainError
from vicecut.domain.hardware import (
    GpuInfo,
    HardwareProfile,
    HardwareTier,
    InvalidModelCatalogError,
    ModelCatalog,
    ModelRecommendationPolicy,
    TierModels,
    WhisperChoice,
)
from vicecut.domain.settings_sections import JudgeProvider

CATALOG_PATH = Path(vicecut.__file__).parent / "model_catalog.json"
TIER_ORDER = list(HardwareTier)


def shipped_catalog() -> ModelCatalog:
    return ModelCatalog.from_mapping(json.loads(CATALOG_PATH.read_text(encoding="utf-8")))


def policy() -> ModelRecommendationPolicy:
    return ModelRecommendationPolicy(shipped_catalog())


def cpu_only(ram_gb: float, ollama: bool = True) -> HardwareProfile:
    return HardwareProfile(cpu_cores=8, ram_gb=ram_gb, gpu=None, ollama_available=ollama)


def with_gpu(vram_gb: float, ram_gb: float = 32.0) -> HardwareProfile:
    return HardwareProfile(8, ram_gb, GpuInfo("NVIDIA GPU", vram_gb), ollama_available=True)


class TestProfile:
    @pytest.mark.parametrize(
        "build",
        [
            lambda: HardwareProfile(0, 8, None, True),
            lambda: HardwareProfile(4, 0, None, True),
            lambda: GpuInfo("", 8),
            lambda: GpuInfo("RTX", -1),
        ],
    )
    def test_invalid(self, build: Callable[[], object]) -> None:
        with pytest.raises(DomainError):
            build()


class TestRecommendationTable:
    def test_production_machine_gets_best_quality(self) -> None:
        rtx = HardwareProfile(16, 32.0, GpuInfo("NVIDIA GeForce RTX 4060 Ti", 16.0), True)
        rec = policy().recommend(rtx)
        assert rec.tier is HardwareTier.GPU_HIGH
        assert rec.whisper == WhisperChoice("large-v3", "cuda", "float16")
        assert rec.llm_model == "qwen2.5:14b-instruct"
        assert rec.judge_provider is JudgeProvider.LLM

    @pytest.mark.parametrize(
        ("profile", "tier", "whisper", "llm"),
        [
            (cpu_only(4), HardwareTier.CPU_LOW, "base", "qwen2.5:3b-instruct"),
            (cpu_only(8), HardwareTier.CPU_MID, "small", "qwen2.5:7b-instruct"),
            (cpu_only(16), HardwareTier.CPU_MID, "small", "qwen2.5:7b-instruct"),
            (cpu_only(32), HardwareTier.CPU_HIGH, "small", "qwen2.5:7b-instruct"),
            (with_gpu(8), HardwareTier.GPU_MID, "medium", "qwen2.5:7b-instruct"),
            (with_gpu(6), HardwareTier.GPU_MID, "medium", "qwen2.5:7b-instruct"),
            (with_gpu(10), HardwareTier.GPU_MID, "medium", "qwen2.5:7b-instruct"),
            (with_gpu(12), HardwareTier.GPU_HIGH, "large-v3", "qwen2.5:14b-instruct"),
            (with_gpu(4, ram_gb=6), HardwareTier.CPU_LOW, "base", "qwen2.5:3b-instruct"),
        ],
    )
    def test_table_rows(
        self, profile: HardwareProfile, tier: HardwareTier, whisper: str, llm: str
    ) -> None:
        rec = policy().recommend(profile)
        assert (rec.tier, rec.whisper.model, rec.llm_model) == (tier, whisper, llm)

    def test_cpu_whisper_runs_int8_on_small_machines(self) -> None:
        assert policy().recommend(cpu_only(4)).whisper == WhisperChoice("base", "cpu", "int8")

    def test_low_ram_suggests_fewer_sessions(self) -> None:
        assert policy().recommend(cpu_only(4)).max_sessions == 2
        assert policy().recommend(cpu_only(12)).max_sessions is None

    def test_no_ollama_falls_back_to_heuristic_judge(self) -> None:
        rec = policy().recommend(cpu_only(12, ollama=False))
        assert rec.judge_provider is JudgeProvider.HEURISTIC
        assert rec.llm_model is None
        assert rec.whisper.model == "small"


class TestCatalog:
    def test_shipped_catalog_covers_every_tier(self) -> None:
        assert set(shipped_catalog().tiers) == set(HardwareTier)

    def test_names_come_from_the_catalog(self) -> None:
        custom = {
            tier: TierModels(WhisperChoice(f"w-{tier}", "cpu", "int8"), f"llm-{tier}")
            for tier in HardwareTier
        }
        rec = ModelRecommendationPolicy(ModelCatalog(custom)).recommend(cpu_only(4))
        assert (rec.whisper.model, rec.llm_model) == ("w-cpu_low", "llm-cpu_low")

    def test_missing_tier_rejected(self) -> None:
        with pytest.raises(InvalidModelCatalogError):
            ModelCatalog({})

    @pytest.mark.parametrize(
        "mutate",
        [
            lambda d: d.pop("tiers"),
            lambda d: d["tiers"].pop("gpu_high"),
            lambda d: d["tiers"].update({"tpu": d["tiers"]["cpu_low"]}),
            lambda d: d["tiers"]["cpu_low"].update({"llm": ""}),
            lambda d: d["tiers"]["cpu_low"].update({"whisper": "base"}),
            lambda d: d["tiers"]["cpu_low"]["whisper"].update({"device": 3}),
            lambda d: d["tiers"]["cpu_low"].update({"max_sessions": 0}),
            lambda d: d["tiers"]["cpu_low"].update({"max_sessions": True}),
        ],
    )
    def test_malformed_catalog_rejected(self, mutate: Callable[[Any], object]) -> None:
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        mutate(data)
        with pytest.raises(InvalidModelCatalogError):
            ModelCatalog.from_mapping(data)


profiles = st.builds(
    HardwareProfile,
    cpu_cores=st.integers(min_value=1, max_value=64),
    ram_gb=st.floats(min_value=0.5, max_value=256),
    gpu=st.none() | st.builds(GpuInfo, st.just("NVIDIA"), st.floats(min_value=0, max_value=80)),
    ollama_available=st.booleans(),
)


@given(profiles)
def test_every_profile_gets_a_catalog_entry(profile: HardwareProfile) -> None:
    catalog = shipped_catalog()
    rec = ModelRecommendationPolicy(catalog).recommend(profile)
    assert rec.whisper == catalog.tiers[rec.tier].whisper
    if profile.ollama_available:
        assert rec.llm_model == catalog.tiers[rec.tier].llm
    else:
        assert (rec.judge_provider, rec.llm_model) == (JudgeProvider.HEURISTIC, None)


@given(
    st.floats(min_value=0.5, max_value=256),
    st.floats(min_value=0, max_value=40),
    st.floats(min_value=0, max_value=40),
)
def test_more_vram_never_lowers_the_tier(ram: float, vram_a: float, vram_b: float) -> None:
    low, high = sorted((vram_a, vram_b))
    tier_low = policy().tier_for(with_gpu(low, ram))
    tier_high = policy().tier_for(with_gpu(high, ram))
    assert TIER_ORDER.index(tier_low) <= TIER_ORDER.index(tier_high)
