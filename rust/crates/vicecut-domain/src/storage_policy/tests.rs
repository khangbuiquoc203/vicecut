//! Translated from `python/tests/unit/engine/test_storage_policy.py`. The hypothesis property
//! becomes a loop over seeded random folders.

use std::collections::HashSet;

use super::*;

const NONE: Vec<StoredClip> = Vec::new();

fn now() -> Timestamp {
    "2026-11-21T12:00:00Z".parse().expect("a valid time")
}

fn ago(hours: i64) -> Timestamp {
    now() - SignedDuration::from_hours(hours)
}

fn clip_at(id: &str, status: &str, hours_ago: i64, size: i64) -> StoredClip {
    StoredClip::new(id, status, size, ago(hours_ago)).expect("a valid clip")
}

fn clip(id: &str, status: &str, days_ago: i64) -> StoredClip {
    clip_at(id, status, days_ago * 24, GB)
}

fn policy(keep_days: i64, quota_bytes: i64) -> StoragePolicy {
    StoragePolicy::new(keep_days, quota_bytes).expect("valid limits")
}

fn total(clips: &[StoredClip], other: i64) -> i64 {
    clips.iter().map(StoredClip::size_bytes).sum::<i64>() + other
}

fn ids(clips: &[StoredClip]) -> Vec<&str> {
    clips.iter().map(StoredClip::clip_id).collect()
}

#[test]
fn deletes_published_and_rejected_older_than_keep_days() {
    let clips = [
        clip("old-pub", "published", 10),
        clip("old-rej", "rejected", 8),
        clip("new-pub", "published", 2),
        clip("old-pending", "pending_review", 30),
    ];
    let chosen = policy(7, 100 * GB).clips_to_delete(&clips, total(&clips, 0), now());
    assert_eq!(ids(&chosen), ["old-pub", "old-rej"]);
}

#[test]
fn over_the_limit_deletes_oldest_deletable_until_under() {
    let clips = [
        clip("c", "published", 1),
        clip("a", "published", 3),
        clip("b", "rejected", 2),
        clip("keep", "approved", 5),
        clip("sched", "scheduled", 5),
    ];
    let chosen = policy(30, 3 * GB).clips_to_delete(&clips, total(&clips, 0), now());
    assert_eq!(ids(&chosen), ["a", "b"]);
}

#[test]
fn the_limit_counts_the_whole_data_folder() {
    let p = policy(0, 10 * GB);
    let clips = [clip("a", "published", 3), clip("b", "published", 2)];
    assert!(
        p.clips_to_delete(&clips, total(&clips, 0), now())
            .is_empty(),
        "2 GB of 10"
    );
    let chosen = p.clips_to_delete(&clips, total(&clips, 9 * GB), now());
    assert_eq!(ids(&chosen), ["a"], "11 GB in all");
}

#[test]
fn zero_switches_a_rule_off() {
    let clips = [clip_at("a", "published", 400 * 24, 60 * GB)];
    assert_eq!(policy(0, 0).clips_to_delete(&clips, 60 * GB, now()), NONE);
    assert!(!policy(30, 0).over(1_000_000_000_000_000));
}

#[test]
fn never_deletes_protected_even_over_the_limit() {
    let clips: Vec<StoredClip> = PROTECTED_STATUSES.iter().map(|s| clip(s, s, 100)).collect();
    assert_eq!(
        policy(1, 1).clips_to_delete(&clips, total(&clips, 0), now()),
        NONE
    );
}

#[test]
fn unknown_status_is_kept() {
    let p = policy(1, 1);
    assert_eq!(
        p.clips_to_delete(&[clip("x", "rendered", 100)], 100 * GB, now()),
        NONE
    );
    assert!(!p.is_deletable(&clip("x", "failed", 100), now()));
}

#[test]
fn rejected_auto_is_deletable() {
    assert!(StoragePolicy::default().is_deletable(&clip("x", "rejected_auto", 1), now()));
}

#[test]
fn leftover_footage_goes_once_a_day_old_even_without_a_limit() {
    let fresh = clip_at("scan-running", LEFTOVER, 12, GB);
    let old = clip("cut-short", LEFTOVER, 2);
    let chosen = policy(0, 0).clips_to_delete(&[fresh, old.clone()], GB, now());
    assert_eq!(chosen, [old]);
}

#[test]
fn a_kept_older_clip_does_not_hide_younger_leftover_footage() {
    let kept = clip("pub", "published", 3);
    let leftover = clip("cut-short", LEFTOVER, 2);
    let chosen = policy(30, 100 * GB).clips_to_delete(&[kept, leftover.clone()], 2 * GB, now());
    assert_eq!(chosen, [leftover]);
}

#[test]
fn within_the_limit_and_recent_deletes_nothing() {
    let chosen = policy(7, 10 * GB).clips_to_delete(&[clip("a", "published", 1)], GB, now());
    assert_eq!(chosen, NONE);
}

#[test]
fn rejects_negative_limits() {
    let message = "keep_days and quota_bytes must be >= 0";
    for (days, quota) in [(-1, 0), (1, -1)] {
        let error = StoragePolicy::new(days, quota).err();
        assert_eq!(error, Some(DomainError::Invariant(message.into())));
    }
}

#[test]
fn stored_clip_and_usage_validation() -> Result<(), DomainError> {
    let no_id = StoredClip::new("", "published", 1, now()).err();
    assert_eq!(
        no_id,
        Some(DomainError::Invariant("clip_id is required".into()))
    );
    assert!(StoredClip::new("a", "published", -1, now()).is_err());
    assert!(StorageUsage::new(vec![("clips".into(), -1)]).is_err());
    let usage = StorageUsage::new(vec![("clips".into(), 2), ("footage".into(), 3)])?;
    assert_eq!(usage.total(), 5);
    Ok(())
}

/// A small seeded generator, so the random folders are the same on every machine.
struct Folders(u64);

impl Folders {
    fn next(&mut self, below: u64) -> i64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        i64::try_from(self.0 % below).unwrap_or(0)
    }
}

fn random_folder(folders: &mut Folders) -> Vec<StoredClip> {
    let statuses = ["published", "rejected", "approved", "pending_review"];
    (0..folders.next(21))
        .map(|i| {
            let status = statuses[usize::try_from(folders.next(4)).unwrap_or(0)];
            clip_at(
                &format!("c{i}"),
                status,
                (i % 9) * 24,
                folders.next(10 * 1024) * 1024 * 1024,
            )
        })
        .collect()
}

#[test]
fn result_is_oldest_first_deletable_and_meets_the_limit_when_possible() {
    let mut folders = Folders(2026);
    for _ in 0..500 {
        let clips = random_folder(&mut folders);
        let (quota, other) = (
            1 + folders.next(50 * 1024) * 1024 * 1024,
            folders.next(20) * GB,
        );
        let p = policy(30, quota);
        let chosen = p.clips_to_delete(&clips, total(&clips, other), now());
        assert!(chosen.iter().all(|c| p.is_deletable(c, now())));
        assert!(
            chosen
                .windows(2)
                .all(|w| w[0].finished_at() <= w[1].finished_at())
        );
        let remaining: Vec<StoredClip> =
            clips.into_iter().filter(|c| !chosen.contains(c)).collect();
        let fits = total(&remaining, other) <= quota;
        assert!(fits || !remaining.iter().any(|c| p.is_deletable(c, now())));
    }
}

#[test]
fn deletes_inactive_recordings_after_grace() -> Result<(), DomainError> {
    let retention = RecordingRetention::new(SignedDuration::from_hours(1))?;
    let recordings = [
        StoredRecording::new("ended-long-ago", ago(2), 10)?,
        StoredRecording::new("ended-recently", now() - SignedDuration::from_mins(30), 10)?,
        StoredRecording::new("still-live", ago(5), 10)?,
    ];
    let active = HashSet::from(["still-live".to_owned()]);
    let chosen = retention.recordings_to_delete(&recordings, &active, now());
    let ids: Vec<&str> = chosen.iter().map(StoredRecording::video_id).collect();
    assert_eq!(ids, ["ended-long-ago"]);
    Ok(())
}

#[test]
fn recording_validation() {
    assert!(RecordingRetention::new(SignedDuration::from_secs(-1)).is_err());
    assert!(StoredRecording::new("", now(), 0).is_err());
    assert!(StoredRecording::new("v", now(), -5).is_err());
}
