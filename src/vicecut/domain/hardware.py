"""Detected hardware and the Whisper/LLM models recommended for it.

The policy only picks a tier; model names come from a ``ModelCatalog`` built from data
(``model_catalog.json``), so changing a model never touches this code.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from vicecut.domain.errors import DomainError
from vicecut.domain.settings_sections import JudgeProvider

GPU_HIGH_MIN_VRAM_GB = 12.0
GPU_MID_MIN_VRAM_GB = 6.0  # below this the GPU is ignored and the CPU tiers apply
CPU_MID_MIN_RAM_GB = 8.0
CPU_HIGH_MIN_RAM_GB = 16.0  # strictly more than this


class HardwareTier(StrEnum):
    """Ordered from the weakest to the strongest machine."""

    CPU_LOW = "cpu_low"
    CPU_MID = "cpu_mid"
    CPU_HIGH = "cpu_high"
    GPU_MID = "gpu_mid"
    GPU_HIGH = "gpu_high"


class InvalidModelCatalogError(DomainError):
    """The model catalog data is malformed or misses a tier."""


@dataclass(frozen=True, slots=True)
class GpuInfo:
    name: str
    vram_gb: float

    def __post_init__(self) -> None:
        if not self.name.strip() or self.vram_gb < 0:
            raise DomainError(f"invalid GPU: {self.name!r} {self.vram_gb} GB")


@dataclass(frozen=True, slots=True)
class HardwareProfile:
    """``gpu`` None = no NVIDIA (CUDA) GPU detected."""

    cpu_cores: int
    ram_gb: float
    gpu: GpuInfo | None
    ollama_available: bool

    def __post_init__(self) -> None:
        if self.cpu_cores < 1 or self.ram_gb <= 0:
            raise DomainError(f"invalid hardware: {self.cpu_cores} cores, {self.ram_gb} GB")


@dataclass(frozen=True, slots=True)
class WhisperChoice:
    model: str
    device: str
    compute_type: str


@dataclass(frozen=True, slots=True)
class TierModels:
    """``max_sessions``: a lower live-session limit suggested for weak machines (None = keep)."""

    whisper: WhisperChoice
    llm: str
    max_sessions: int | None = None


@dataclass(frozen=True, slots=True)
class ModelCatalog:
    tiers: Mapping[HardwareTier, TierModels]

    def __post_init__(self) -> None:
        missing = set(HardwareTier) - set(self.tiers)
        if missing:
            raise InvalidModelCatalogError(f"catalog misses tiers: {sorted(missing)}")

    @classmethod
    def from_mapping(cls, data: Mapping[str, object]) -> ModelCatalog:
        """Build from parsed JSON (``model_catalog.json``)."""
        tiers = _mapping(data.get("tiers"), "tiers")
        unknown = set(tiers) - {tier.value for tier in HardwareTier}
        if unknown:
            raise InvalidModelCatalogError(f"unknown tiers: {sorted(unknown)}")
        return cls({tier: _tier_models(tiers.get(tier.value), tier) for tier in HardwareTier})


@dataclass(frozen=True, slots=True)
class ModelRecommendation:
    """``llm_model`` None = no Ollama: the heuristic judge is used instead."""

    tier: HardwareTier
    whisper: WhisperChoice
    judge_provider: JudgeProvider
    llm_model: str | None
    max_sessions: int | None


@dataclass(frozen=True, slots=True)
class ModelRecommendationPolicy:
    catalog: ModelCatalog

    def tier_for(self, profile: HardwareProfile) -> HardwareTier:
        vram = profile.gpu.vram_gb if profile.gpu is not None else 0.0
        if vram >= GPU_HIGH_MIN_VRAM_GB:
            return HardwareTier.GPU_HIGH
        if vram >= GPU_MID_MIN_VRAM_GB:
            return HardwareTier.GPU_MID
        if profile.ram_gb < CPU_MID_MIN_RAM_GB:
            return HardwareTier.CPU_LOW
        if profile.ram_gb <= CPU_HIGH_MIN_RAM_GB:
            return HardwareTier.CPU_MID
        return HardwareTier.CPU_HIGH

    def recommend(self, profile: HardwareProfile) -> ModelRecommendation:
        tier = self.tier_for(profile)
        models = self.catalog.tiers[tier]
        if profile.ollama_available:
            judge, llm = JudgeProvider.LLM, models.llm
        else:
            judge, llm = JudgeProvider.HEURISTIC, None
        return ModelRecommendation(tier, models.whisper, judge, llm, models.max_sessions)


def _tier_models(value: object, tier: HardwareTier) -> TierModels:
    data = _mapping(value, tier.value)
    whisper = _mapping(data.get("whisper"), f"{tier}.whisper")
    return TierModels(
        whisper=WhisperChoice(
            model=_text(whisper, "model", tier),
            device=_text(whisper, "device", tier),
            compute_type=_text(whisper, "compute_type", tier),
        ),
        llm=_text(data, "llm", tier),
        max_sessions=_max_sessions(data.get("max_sessions"), tier),
    )


def _mapping(value: object, where: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise InvalidModelCatalogError(f"{where}: expected an object")
    entries: Mapping[object, object] = value
    return {str(key): item for key, item in entries.items()}


def _text(data: Mapping[str, object], key: str, tier: HardwareTier) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InvalidModelCatalogError(f"{tier}.{key}: expected a non-empty string")
    return value


def _max_sessions(value: object, tier: HardwareTier) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise InvalidModelCatalogError(f"{tier}.max_sessions: expected a positive integer")
    return value
