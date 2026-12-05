"""Stopping a process must stop its children too.

On Windows ``ffmpeg`` is often a launcher (Chocolatey's shim) that starts the real ffmpeg and waits
for it. ``Popen.terminate()`` only ends the launcher: the real ffmpeg is orphaned and keeps
recording for ever. These tests use a parent that starts a long-running child, as the launcher does.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from vicecut.adapters.media.process import ManagedProcess, kill_tree, spawn_managed

PARENT = (
    "import subprocess, sys, time\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "open(sys.argv[1], 'w').write(str(child.pid))\n"
    "time.sleep(120)\n"
)


def alive(pid: int) -> bool:
    if sys.platform == "win32":
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, check=False
        ).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def wait_for(path: Path) -> int:
    for _ in range(100):
        if path.exists() and path.read_text():
            return int(path.read_text())
        time.sleep(0.1)
    raise AssertionError("the child never started")


def gone(pid: int) -> bool:
    for _ in range(50):
        if not alive(pid):
            return True
        time.sleep(0.1)
    return False


@pytest.fixture
def child_pid_file(tmp_path: Path) -> Path:
    return tmp_path / "child.pid"


def test_kill_tree_ends_the_children_as_well(child_pid_file: Path) -> None:
    parent = spawn_managed(
        [sys.executable, "-c", PARENT, str(child_pid_file)], tmp_log(child_pid_file)
    )
    child = wait_for(child_pid_file)
    assert alive(child) and parent.poll() is None
    parent.kill()
    parent.wait(timeout=15)
    assert gone(child), "the child was orphaned"


def test_terminate_also_ends_the_children(child_pid_file: Path) -> None:
    parent = spawn_managed(
        [sys.executable, "-c", PARENT, str(child_pid_file)], tmp_log(child_pid_file)
    )
    child = wait_for(child_pid_file)
    parent.terminate()
    assert parent.wait(timeout=15) is not None
    assert gone(child)


def tmp_log(file: Path) -> Path:
    return file.parent / "process.log"


def test_kill_tree_on_a_finished_process_is_harmless() -> None:
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    process.wait()
    kill_tree(process)  # nothing to kill, nothing raised
    assert isinstance(ManagedProcess(process).poll(), int)
