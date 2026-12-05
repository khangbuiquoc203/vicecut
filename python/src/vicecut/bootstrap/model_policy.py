"""The model recommendation policy, loaded from the catalog that ships with the package."""

from __future__ import annotations

import json
from importlib import resources

from vicecut.domain.hardware import ModelCatalog, ModelRecommendationPolicy


def shipped_policy() -> ModelRecommendationPolicy:
    text = resources.files("vicecut").joinpath("model_catalog.json").read_text("utf-8")
    return ModelRecommendationPolicy(ModelCatalog.from_mapping(json.loads(text)))
