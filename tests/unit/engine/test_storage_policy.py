from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.errors import DomainError
from vicecut.domain.storage_policy import (
    PROTECTED_STATUSES,
    RecordingRetention,
    StoragePolicy,
    StoredClip,
    StoredRecording,
)

NOW = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
GB = 1024**3


def clip(clip_id: str, status: str, days_ago: float, size: int = GB) -> StoredClip:
    return StoredClip(clip_id, status, size, NOW - timedelta(days=days_ago))


class TestStoragePolicy:
    def test_deletes_published_and_rejected_older_than_keep_days(self) -> None:
        policy = StoragePolicy(keep_days=7, quota_bytes=100 * GB)
        clips = [
            clip("old-pub", "published", 10),
            clip("old-rej", "rejected", 8),
            clip("new-pub", "published", 2),
            clip("old-pending", "pending_review", 30),
        ]
        assert [c.clip_id for c in policy.clips_to_delete(clips, NOW)] == ["old-pub", "old-rej"]

    def test_over_quota_deletes_oldest_deletable_until_under(self) -> None:
        policy = StoragePolicy(keep_days=30, quota_bytes=3 * GB)
        clips = [
            clip("c", "published", 1),
            clip("a", "published", 3),
            clip("b", "rejected", 2),
            clip("keep", "approved", 5),
            clip("sched", "scheduled", 5),
        ]
        assert [c.clip_id for c in policy.clips_to_delete(clips, NOW)] == ["a", "b"]

    def test_never_deletes_protected_even_over_quota(self) -> None:
        policy = StoragePolicy(keep_days=0, quota_bytes=0)
        clips = [clip(s, s, 100) for s in sorted(PROTECTED_STATUSES)]
        assert policy.clips_to_delete(clips, NOW) == []

    def test_unknown_status_is_kept(self) -> None:
        policy = StoragePolicy(keep_days=0, quota_bytes=0)
        assert policy.clips_to_delete([clip("x", "rendered", 100)], NOW) == []
        assert not policy.is_deletable(clip("x", "failed", 100))

    def test_rejected_auto_is_deletable(self) -> None:
        assert StoragePolicy().is_deletable(clip("x", "rejected_auto", 1))

    def test_within_quota_and_recent_deletes_nothing(self) -> None:
        policy = StoragePolicy(keep_days=7, quota_bytes=10 * GB)
        assert policy.clips_to_delete([clip("a", "published", 1)], NOW) == []

    @pytest.mark.parametrize(("days", "quota"), [(-1, 0), (1, -1)])
    def test_rejects_negative_limits(self, days: int, quota: int) -> None:
        with pytest.raises(DomainError):
            StoragePolicy(keep_days=days, quota_bytes=quota)

    def test_stored_clip_validation(self) -> None:
        with pytest.raises(DomainError):
            StoredClip("", "published", 1, NOW)
        with pytest.raises(DomainError):
            StoredClip("a", "published", -1, NOW)

    @given(
        sizes=st.lists(st.integers(min_value=0, max_value=10 * GB), max_size=20),
        statuses=st.lists(
            st.sampled_from(["published", "rejected", "approved", "pending_review"]),
            min_size=20,
            max_size=20,
        ),
        quota=st.integers(min_value=0, max_value=50 * GB),
    )
    def test_result_is_oldest_first_deletable_and_meets_quota_when_possible(
        self, sizes: list[int], statuses: list[str], quota: int
    ) -> None:
        clips = [
            clip(f"c{i}", statuses[i], days_ago=i % 9, size=size) for i, size in enumerate(sizes)
        ]
        policy = StoragePolicy(keep_days=30, quota_bytes=quota)
        chosen = policy.clips_to_delete(clips, NOW)
        assert all(policy.is_deletable(c) for c in chosen)
        assert [c.finished_at for c in chosen] == sorted(c.finished_at for c in chosen)
        remaining = [c for c in clips if c not in chosen]
        total = sum(c.size_bytes for c in remaining)
        assert total <= quota or not any(policy.is_deletable(c) for c in remaining)


class TestRecordingRetention:
    def test_deletes_inactive_recordings_after_grace(self) -> None:
        retention = RecordingRetention(grace=timedelta(hours=1))
        recordings = [
            StoredRecording("ended-long-ago", NOW - timedelta(hours=2), 10),
            StoredRecording("ended-recently", NOW - timedelta(minutes=30), 10),
            StoredRecording("still-live", NOW - timedelta(hours=5), 10),
        ]
        chosen = retention.recordings_to_delete(recordings, frozenset({"still-live"}), NOW)
        assert [r.video_id for r in chosen] == ["ended-long-ago"]

    def test_validation(self) -> None:
        with pytest.raises(DomainError):
            RecordingRetention(grace=timedelta(seconds=-1))
        with pytest.raises(DomainError):
            StoredRecording("", NOW, 0)
        with pytest.raises(DomainError):
            StoredRecording("v", NOW, -5)
