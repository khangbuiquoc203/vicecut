//! Disk retention against what Python answered (`tests/fixtures/storage_policy.json`): which
//! clips each policy deletes and in what order across seeded random data folders, recordings
//! past their grace, and every check's message.
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use std::collections::HashSet;

use jiff::{SignedDuration, Timestamp};
use serde::Deserialize;
use serde_json::Value;
use vicecut_domain::errors::DomainError;
use vicecut_domain::storage_policy::{
    GB, RecordingRetention, StoragePolicy, StorageUsage, StoredClip, StoredRecording,
};

#[derive(Deserialize)]
struct Fixture {
    now: String,
    policies: Vec<(i64, i64)>,
    checks: Vec<Case<ChecksInput>>,
    clip_checks: Vec<Case<ClipInput>>,
    usages: Vec<Case<UsageInput>>,
    graces: Vec<Case<GraceInput>>,
    folders: Vec<Folder>,
    recordings: Vec<RecordingCase>,
}

#[derive(Deserialize)]
struct Case<I> {
    #[serde(flatten)]
    input: I,
    #[serde(default)]
    ok: Value,
    error: Option<String>,
}

#[derive(Debug, Deserialize)]
struct ChecksInput {
    limits: (i64, i64),
}

#[derive(Debug, Deserialize)]
struct ClipInput {
    id: String,
    size: i64,
}

#[derive(Debug, Deserialize)]
struct UsageInput {
    parts: Vec<(String, i64)>,
}

#[derive(Debug, Deserialize)]
struct GraceInput {
    grace: i64,
}

#[derive(Deserialize)]
struct Folder {
    clips: Vec<(String, String, i64, i64)>,
    other: i64,
    chosen: Vec<Vec<String>>,
}

#[derive(Deserialize)]
struct RecordingCase {
    recordings: Vec<(String, i64)>,
    active: Vec<String>,
    grace: i64,
    chosen: Vec<String>,
}

fn fixture() -> Fixture {
    let text = include_str!("fixtures/storage_policy.json");
    serde_json::from_str(text).expect("the fixture parses")
}

fn now(f: &Fixture) -> Timestamp {
    f.now.parse().expect("an ISO time")
}

/// Python's answer and Rust's must agree: the same value, or the same message.
fn assert_same<I: std::fmt::Debug>(case: &Case<I>, rust: Result<Value, DomainError>) {
    let python = case.error.clone().map_or_else(|| Ok(case.ok.clone()), Err);
    assert_eq!(rust.map_err(|e| e.to_string()), python, "{:?}", case.input);
}

#[test]
fn every_check_matches_python() {
    let f = fixture();
    for case in &f.checks {
        let (days, quota) = case.input.limits;
        assert_same(
            case,
            StoragePolicy::new(days, quota).map(|p| Value::Bool(p.over(GB))),
        );
    }
    for case in &f.clip_checks {
        let clip = StoredClip::new(&case.input.id, "x", case.input.size, now(&f));
        assert_same(case, clip.map(|_| Value::Bool(true)));
    }
    for case in &f.usages {
        let usage = StorageUsage::new(case.input.parts.clone());
        assert_same(case, usage.map(|u| Value::from(u.total())));
    }
    for case in &f.graces {
        let retention = RecordingRetention::new(SignedDuration::from_secs(case.input.grace));
        assert_same(case, retention.map(|_| Value::Bool(true)));
    }
}

fn clips(folder: &Folder, now: Timestamp) -> Vec<StoredClip> {
    let clip = |(id, status, size, age): &(String, String, i64, i64)| {
        StoredClip::new(id, status, *size, now - SignedDuration::from_secs(*age))
            .expect("a valid clip")
    };
    folder.clips.iter().map(clip).collect()
}

#[test]
fn every_policy_deletes_what_python_deletes_in_the_same_order() {
    let f = fixture();
    for folder in &f.folders {
        let clips = clips(folder, now(&f));
        let used = clips.iter().map(StoredClip::size_bytes).sum::<i64>() + folder.other;
        for (&(days, quota), python) in f.policies.iter().zip(&folder.chosen) {
            let policy = StoragePolicy::new(days, quota).expect("valid limits");
            let chosen = policy.clips_to_delete(&clips, used, now(&f));
            let ids: Vec<&str> = chosen.iter().map(StoredClip::clip_id).collect();
            assert_eq!(
                ids, *python,
                "{:?} with {days} days, {quota} bytes",
                folder.clips
            );
        }
    }
}

#[test]
fn recordings_past_their_grace_match_python() {
    let f = fixture();
    let now = now(&f);
    for case in f.recordings {
        let found: Vec<StoredRecording> = case
            .recordings
            .iter()
            .map(|(id, age)| {
                StoredRecording::new(id, now - SignedDuration::from_secs(*age), 0).expect("valid")
            })
            .collect();
        let retention =
            RecordingRetention::new(SignedDuration::from_secs(case.grace)).expect("valid");
        let active: HashSet<String> = case.active.into_iter().collect();
        let chosen = retention.recordings_to_delete(&found, &active, now);
        let ids: Vec<&str> = chosen.iter().map(StoredRecording::video_id).collect();
        assert_eq!(ids, case.chosen, "{:?}", case.recordings);
    }
}
