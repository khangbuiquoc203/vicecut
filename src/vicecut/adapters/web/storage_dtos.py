"""Storage DTOs (the Settings > Storage panel and the dashboard warning)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from vicecut.application.maintenance import CleanupReport, StorageStatus


class StoragePartOut(BaseModel):
    name: str = Field(description="clips | footage | recordings | other")
    bytes: int


class StorageOut(BaseModel):
    used_bytes: int
    limit_bytes: int = Field(description="0: no limit")
    keep_days: int = Field(description="0: finished clips keep their files")
    over_limit: bool = Field(description="New scans wait until space is freed")
    freeable_bytes: int = Field(description="What a cleanup could delete if it had to")
    parts: list[StoragePartOut]

    @classmethod
    def of(cls, status: StorageStatus) -> StorageOut:
        parts = [StoragePartOut(name=n, bytes=b) for n, b in status.usage.parts.items()]
        return cls(
            used_bytes=status.usage.total,
            limit_bytes=status.limit_bytes,
            keep_days=status.keep_days,
            over_limit=status.over_limit,
            freeable_bytes=status.freeable_bytes,
            parts=parts,
        )


class CleanupOut(BaseModel):
    deleted: int = Field(description="Clips and leftover folders whose files were deleted")
    freed_bytes: int
    failed: int

    @classmethod
    def of(cls, report: CleanupReport) -> CleanupOut:
        return cls(
            deleted=len(report.deleted), freed_bytes=report.freed_bytes, failed=len(report.failed)
        )
