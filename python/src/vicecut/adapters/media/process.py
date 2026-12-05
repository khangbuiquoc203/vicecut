"""Start and stop external programs together with everything they start.

Why: on Windows ``ffmpeg`` on the PATH is often a launcher (for example Chocolatey's shim) that
starts the real ffmpeg and waits for it. Ending only the launcher orphans the real ffmpeg, which
then records for ever. So a program is always started in its own process group and always
stopped as a tree (``taskkill /T`` on Windows, a signal to the whole group elsewhere).
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_TASKKILL_TIMEOUT_S = 15


def kill_tree(process: subprocess.Popen[Any], graceful: bool = False) -> None:
    """End ``process`` and its descendants; harmless when it has already finished.

    ``graceful`` asks politely where the platform allows it (SIGTERM to the group); on Windows
    there is no polite way for a console program without a window, so it is always forced."""
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        _taskkill(process)
        return
    sent = signal.SIGTERM if graceful else signal.SIGKILL
    try:
        os.killpg(process.pid, sent)
    except ProcessLookupError:
        return
    except PermissionError:
        process.kill()


def _taskkill(process: subprocess.Popen[Any]) -> None:
    command = ["taskkill", "/PID", str(process.pid), "/T", "/F"]
    try:
        subprocess.run(command, capture_output=True, timeout=_TASKKILL_TIMEOUT_S, check=False)
    except (subprocess.TimeoutExpired, OSError):
        process.kill()  # at least the program we started


class ManagedProcess:
    """A ``Popen`` whose ``terminate`` and ``kill`` take the whole process tree down."""

    def __init__(self, process: subprocess.Popen[Any]) -> None:
        self._process = process

    @property
    def pid(self) -> int:
        return self._process.pid

    def poll(self) -> int | None:
        return self._process.poll()

    def wait(self, timeout: float | None = None) -> int:
        return self._process.wait(timeout)

    def terminate(self) -> None:
        kill_tree(self._process, graceful=True)

    def kill(self) -> None:
        kill_tree(self._process)


def spawn_managed(command: Sequence[str], log_file: Path) -> ManagedProcess:
    """Start a long-running program (stdin closed, stdout dropped, stderr to ``log_file``)."""
    with log_file.open("ab") as log:
        process = subprocess.Popen(
            list(command),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=log,
            **group_options(),
        )
    return ManagedProcess(process)


def group_options() -> dict[str, Any]:
    """``Popen`` options that put the program in its own group, so the tree can be signalled."""
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def run_capturing(
    command: Sequence[str], timeout_s: float, cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Like ``subprocess.run(capture_output=True, text=True, timeout=...)``, but a timeout ends the
    whole tree, not just the program that was started. Raises ``subprocess.TimeoutExpired``."""
    process = subprocess.Popen(
        list(command),
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        **group_options(),
    )
    try:
        out, err = process.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_tree(process)
        process.communicate()
        raise
    except BaseException:
        kill_tree(process)
        raise
    return subprocess.CompletedProcess(list(command), process.returncode, out, err)
