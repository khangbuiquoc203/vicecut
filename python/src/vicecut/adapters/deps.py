"""Lazy import of heavy optional dependencies with an actionable error message."""

from __future__ import annotations

import importlib
from typing import Any

from vicecut.domain.errors import ConfigError


def require(module: str, package: str) -> Any:
    """Import ``module`` or raise ``ConfigError`` telling the user which package to install."""
    try:
        return importlib.import_module(module)
    except ImportError as exc:
        raise ConfigError(f"missing dependency '{package}': run `pip install {package}`") from exc
