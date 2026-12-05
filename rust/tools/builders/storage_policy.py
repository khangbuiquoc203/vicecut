"""Fixtures for `domain/storage_policy.py`: seeded random data folders (statuses, ages around
the limits, sizes around the quota), which clips each policy deletes and in what order, the
leftover grace day, recordings past their grace, and every check's message."""

from __future__ import annotations

import random
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from vicecut.domain.errors import DomainError
from vicecut.domain.storage_policy import (
    GB,
    RecordingRetention,
    StoragePolicy,
    StorageUsage,
    StoredClip,
    StoredRecording,
)

NOW = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
STATUSES = [
    "published", "rejected", "rejected_auto", "leftover", "pending_review", "approved",
    "scheduled", "publishing", "rendered", "failed", "", "Published",
]  # fmt: skip
# Ages in seconds, with the edges of a day, a week and 30 days on both sides.
AGES = [0, 1, 3599, 3600, 3601, 86399, 86400, 86401, 7 * 86400, 7 * 86400 + 1, 30 * 86400 - 1,
        30 * 86400, 30 * 86400 + 1, 400 * 86400, -3600]  # fmt: skip
POLICIES = [(30, 50 * GB), (7, 3 * GB), (0, 10 * GB), (0, 0), (1, 1), (30, 0), (3650, GB)]
CHECKS = [(30, 0), (0, 0), (-1, 0), (1, -1)]
CLIP_CHECKS = [("a", 0), ("", 1), ("a", -1)]
USAGES = [[("clips", 2), ("footage", 3)], [], [("clips", -1)], [("a", 1), ("b", 2), ("a", 5)]]
GRACES = [0, 1, 3600, -1]


def _answer(call: Callable[[], object]) -> dict[str, object]:
    try:
        return {"ok": call()}
    except DomainError as error:
        return {"error": str(error)}


def _folder(rng: random.Random) -> list[list[object]]:
    return [
        [f"c{rng.randrange(0, 40)}", rng.choice(STATUSES), rng.choice([0, GB // 2, GB, 3 * GB]),
         rng.choice(AGES)]
        for _ in range(rng.randrange(0, 14))
    ]  # fmt: skip


def _choose(folder: list[list[object]], policy: tuple[int, int], other: int) -> list[str]:
    clips = [
        StoredClip(str(i), str(s), int(z), NOW - timedelta(seconds=int(a))) for i, s, z, a in folder
    ]
    used = sum(c.size_bytes for c in clips) + other
    return [c.clip_id for c in StoragePolicy(*policy).clips_to_delete(clips, used, NOW)]


def _folders(count: int) -> list[dict[str, object]]:
    rng = random.Random(2026)  # noqa: S311 - test data, not a secret
    cases = []
    for _ in range(count):
        folder, other = _folder(rng), rng.choice([0, GB, 9 * GB, 60 * GB])
        chosen = [_choose(folder, p, other) for p in POLICIES]
        cases.append({"clips": folder, "other": other, "chosen": chosen})
    return cases


def _recordings(count: int) -> list[dict[str, object]]:
    rng = random.Random(9)  # noqa: S311 - test data, not a secret
    cases = []
    for _ in range(count):
        recordings = [
            [f"v{rng.randrange(0, 6)}", rng.choice(AGES)] for _ in range(rng.randrange(0, 6))
        ]
        active = sorted({f"v{rng.randrange(0, 6)}" for _ in range(rng.randrange(0, 3))})
        grace = rng.choice([0, 1, 3600, 86400])
        found = [StoredRecording(v, NOW - timedelta(seconds=a)) for v, a in recordings]
        kept = RecordingRetention(timedelta(seconds=grace)).recordings_to_delete(
            found, frozenset(active), NOW
        )
        cases.append(
            {
                "recordings": recordings,
                "active": active,
                "grace": grace,
                "chosen": [r.video_id for r in kept],
            }
        )
    return cases


def storage_policy() -> dict[str, object]:
    return {
        "now": NOW.isoformat().replace("+00:00", "Z"),
        "policies": [list(p) for p in POLICIES],
        "checks": [
            {"limits": list(c)} | _answer(lambda c=c: StoragePolicy(*c).over(GB)) for c in CHECKS
        ],
        "clip_checks": [
            {"id": i, "size": s} | _answer(lambda i=i, s=s: StoredClip(i, "x", s, NOW) is not None)
            for i, s in CLIP_CHECKS
        ],
        "usages": [{"parts": u} | _answer(lambda u=u: StorageUsage(dict(u)).total) for u in USAGES],
        "graces": [
            {"grace": g} | _answer(lambda g=g: RecordingRetention(timedelta(seconds=g)) is not None)
            for g in GRACES
        ],
        "folders": _folders(300),
        "recordings": _recordings(200),
    }
