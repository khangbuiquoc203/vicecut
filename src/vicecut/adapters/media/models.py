"""Speech models and browsers on this machine: is it there, and fetch it (lazy heavy imports)."""

from __future__ import annotations

from pathlib import Path

from vicecut.adapters.deps import require
from vicecut.domain.errors import ExternalServiceError


def whisper_model_cached(model: str) -> bool:
    """True when faster-whisper already has ``model`` in its cache (no network)."""
    utils = require("faster_whisper.utils", "faster-whisper")
    try:
        utils.download_model(model, local_files_only=True)
    except Exception:
        return False
    return True


class FasterWhisperDownloader:
    def download(self, model: str) -> None:
        utils = require("faster_whisper.utils", "faster-whisper")
        try:
            utils.download_model(model)
        except Exception as exc:
            raise ExternalServiceError(
                f"could not download the speech model {model}: {exc}"
            ) from exc


def chromium_installed() -> bool:
    """True when Playwright's Chromium is installed (``playwright install chromium``)."""
    try:
        sync_api = require("playwright.sync_api", "playwright")
        with sync_api.sync_playwright() as playwright:
            return Path(playwright.chromium.executable_path).exists()
    except Exception:
        return False
