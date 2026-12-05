"""The storage limit wired into Studio: a cleanup every few minutes and before a scan that would
not fit (``StorageService.ensure_room``)."""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.application.maintenance import StorageDeps, StorageService
from vicecut.bootstrap.factories import StudioAdapters
from vicecut.bootstrap.periodic import PeriodicTask

CLEAN_EVERY_S = 600.0
FIRST_CLEAN_AFTER_S = 30.0  # after start-up, once the first page has loaded


@dataclass(frozen=True, slots=True)
class StorageParts:
    service: StorageService
    timer: PeriodicTask


def build_storage_parts(adapters: StudioAdapters) -> StorageParts:
    deps = StorageDeps(
        adapters.clip_files, adapters.disk_usage, adapters.settings_holder, adapters.clock
    )
    service = StorageService(deps)
    timer = PeriodicTask(
        "storage cleanup", service.clean, lambda: CLEAN_EVERY_S, FIRST_CLEAN_AFTER_S
    )
    return StorageParts(service, timer)
