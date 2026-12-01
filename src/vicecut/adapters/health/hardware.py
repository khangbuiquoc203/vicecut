"""Detect the machine's hardware for the model recommendation (no extra dependencies)."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

from vicecut.application.ports.health import CommandRunner
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.hardware import GpuInfo, HardwareProfile

_UNKNOWN_RAM_GB = 8.0  # a middle-of-the-road guess when the OS will not tell us
_GB = 1024**3


def detect_hardware(runner: CommandRunner, ollama_available: bool) -> HardwareProfile:
    return HardwareProfile(
        cpu_cores=os.cpu_count() or 1,
        ram_gb=_ram_gb(runner),
        gpu=_nvidia_gpu(runner),
        ollama_available=ollama_available,
    )


def _nvidia_gpu(runner: CommandRunner) -> GpuInfo | None:
    try:
        out = runner.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], 10
        ).stdout
    except ExternalServiceError:
        return None
    line = out.strip().splitlines()[0] if out.strip() else ""
    name, _, memory_mb = line.rpartition(",")
    try:
        return GpuInfo(name.strip() or "NVIDIA GPU", float(memory_mb) / 1024)
    except ValueError:
        return None


def _ram_gb(runner: CommandRunner) -> float:
    if sys.platform.startswith("win"):
        return _windows_ram_gb()
    if sys.platform == "darwin":
        try:
            return int(runner.run(["sysctl", "-n", "hw.memsize"], 5).stdout.strip()) / _GB
        except (ExternalServiceError, ValueError):
            return _UNKNOWN_RAM_GB
    meminfo = Path("/proc/meminfo")
    try:
        first = meminfo.read_text(encoding="utf-8").splitlines()[0]  # "MemTotal:  16384000 kB"
        return int(first.split()[1]) * 1024 / _GB
    except (OSError, IndexError, ValueError):
        return _UNKNOWN_RAM_GB


def _windows_ram_gb() -> float:
    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_ulong),
            ("load", ctypes.c_ulong),
            ("total_phys", ctypes.c_ulonglong),
            ("avail_phys", ctypes.c_ulonglong),
            ("total_page", ctypes.c_ulonglong),
            ("avail_page", ctypes.c_ulonglong),
            ("total_virtual", ctypes.c_ulonglong),
            ("avail_virtual", ctypes.c_ulonglong),
            ("avail_ext", ctypes.c_ulonglong),
        ]

    status = MemoryStatus()
    status.length = ctypes.sizeof(MemoryStatus)
    try:
        ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))  # type: ignore[attr-defined,unused-ignore]
    except (AttributeError, OSError):
        return _UNKNOWN_RAM_GB
    return status.total_phys / _GB if ok else _UNKNOWN_RAM_GB
