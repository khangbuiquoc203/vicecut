"""The config.toml written by `vicecut init`: the shipped example, adjusted by the environment."""

from __future__ import annotations

from collections.abc import Mapping
from importlib import resources
from pathlib import Path

LLM_BASE_URL_ENV = "VICECUT_LLM_BASE_URL"
_EXAMPLE_BASE_URL = 'base_url = "http://localhost:11434/v1"'


def initial_config(environment: Mapping[str, str]) -> str:
    """The example config; ``VICECUT_LLM_BASE_URL`` (set by docker-compose) points it at Ollama."""
    text = resources.files("vicecut.bootstrap").joinpath("config.example.toml").read_text("utf-8")
    base_url = environment.get(LLM_BASE_URL_ENV, "").strip()
    if base_url and '"' not in base_url and "\n" not in base_url:
        text = text.replace(_EXAMPLE_BASE_URL, f'base_url = "{base_url}"', 1)
    return text


def ensure_config(path: Path, environment: Mapping[str, str]) -> bool:
    """Create ``path`` from the example when it does not exist; True when it was created."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(initial_config(environment), encoding="utf-8")
    return True
