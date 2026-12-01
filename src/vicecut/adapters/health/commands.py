"""Running external programs for the health checks, and telling which platform we are on."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from vicecut.application.ports.health import CommandResult
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.health import Platform


class SubprocessRunner:
    """Fixed argument lists only, never a shell, always a timeout."""

    def run(self, args: Sequence[str], timeout_s: float) -> CommandResult:
        try:
            done = subprocess.run(
                list(args), capture_output=True, text=True, timeout=timeout_s, check=False
            )
        except FileNotFoundError as exc:
            raise ExternalServiceError(f"{args[0]} was not found") from exc
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise ExternalServiceError(f"{args[0]} did not answer: {exc}") from exc
        return CommandResult(done.returncode, done.stdout, done.stderr)


class OsPlatform:
    def platform(self) -> Platform:
        if Path("/.dockerenv").exists() or os.environ.get("VICECUT_IN_DOCKER"):
            return Platform.DOCKER
        if sys.platform.startswith("win"):
            return Platform.WINDOWS
        return Platform.MACOS if sys.platform == "darwin" else Platform.LINUX
