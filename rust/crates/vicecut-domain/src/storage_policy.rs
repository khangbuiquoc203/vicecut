//! Disk retention rules, as pure specifications: which clips and live recordings to delete
//! (`domain/storage_policy.py`).
//!
//! The storage limit covers the whole data folder (clips, the footage kept to rewrite hooks, live
//! recordings, everything). Only the files of finished clips (published or rejected) and footage
//! left behind by a scan that never made a clip are ever deleted; anything still on its way to
//! TikTok, or waiting for review, is protected, and unknown statuses are kept (fail safe). When
//! what is left still does not fit, new scans wait (`DomainError::StorageFull`) instead of
//! deleting more.
//!
//! Ages are compared as `now - written >= limit`, which is Python's `written <= now - limit`
//! without its `OverflowError` for a limit reaching before year 1 (the settings cap `keep_days`
//! at 3650, far from it).

use jiff::{SignedDuration, Timestamp};

use crate::errors::DomainError;

mod recordings;

pub use recordings::{RecordingRetention, StoredRecording};

pub const GB: i64 = 1024 * 1024 * 1024;
/// Footage of a moment that never became a clip (a scan cut short). A scan still running owns
/// fresh footage like this, so it is only deletable once [`LEFTOVER_GRACE`] old.
pub const LEFTOVER: &str = "leftover";
pub const LEFTOVER_GRACE: SignedDuration = SignedDuration::from_hours(24);
pub const DELETABLE_STATUSES: [&str; 4] = ["published", "rejected", "rejected_auto", LEFTOVER];
pub const PROTECTED_STATUSES: [&str; 4] = ["pending_review", "approved", "scheduled", "publishing"];

/// What the cleanup needs to know about one clip's files (video, still, kept footage).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct StoredClip {
    clip_id: String,
    status: String,
    size_bytes: i64,
    /// The newest write among its files.
    finished_at: Timestamp,
}

impl StoredClip {
    /// # Errors
    /// `DomainError::Invariant` for an empty id or a negative size.
    pub fn new(
        clip_id: &str,
        status: &str,
        size_bytes: i64,
        finished_at: Timestamp,
    ) -> Result<Self, DomainError> {
        if clip_id.is_empty() {
            return Err(invariant("clip_id is required"));
        }
        if size_bytes < 0 {
            return Err(invariant("size_bytes must be >= 0"));
        }
        Ok(Self {
            clip_id: clip_id.to_owned(),
            status: status.to_owned(),
            size_bytes,
            finished_at,
        })
    }

    #[must_use]
    pub fn clip_id(&self) -> &str {
        &self.clip_id
    }

    #[must_use]
    pub fn status(&self) -> &str {
        &self.status
    }

    #[must_use]
    pub fn size_bytes(&self) -> i64 {
        self.size_bytes
    }

    #[must_use]
    pub fn finished_at(&self) -> Timestamp {
        self.finished_at
    }
}

/// Bytes used in the data folder, per part (`clips`, `footage`, `recordings`...), in insertion
/// order; a repeated part keeps its first place and its last size, as a Python `dict`.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct StorageUsage {
    parts: Vec<(String, i64)>,
}

impl StorageUsage {
    /// # Errors
    /// `DomainError::Invariant` for a negative size.
    pub fn new(pairs: Vec<(String, i64)>) -> Result<Self, DomainError> {
        let mut parts: Vec<(String, i64)> = Vec::new();
        for (name, size) in pairs {
            match parts.iter_mut().find(|(known, _)| *known == name) {
                Some(part) => part.1 = size,
                None => parts.push((name, size)),
            }
        }
        if parts.iter().any(|&(_, size)| size < 0) {
            return Err(invariant("sizes must be >= 0"));
        }
        Ok(Self { parts })
    }

    #[must_use]
    pub fn parts(&self) -> &[(String, i64)] {
        &self.parts
    }

    /// The sum, saturating at `i64::MAX` (8 EiB) where Python's `int` would keep growing.
    #[must_use]
    pub fn total(&self) -> i64 {
        self.parts
            .iter()
            .fold(0_i64, |sum, &(_, size)| sum.saturating_add(size))
    }
}

/// Keep finished clips `keep_days` days and the data folder within `quota_bytes`; 0 switches
/// either rule off.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct StoragePolicy {
    keep_days: i64,
    quota_bytes: i64,
}

impl Default for StoragePolicy {
    fn default() -> Self {
        Self {
            keep_days: 30,
            quota_bytes: 50 * GB,
        }
    }
}

impl StoragePolicy {
    /// # Errors
    /// `DomainError::Invariant` for a negative limit.
    pub fn new(keep_days: i64, quota_bytes: i64) -> Result<Self, DomainError> {
        if keep_days < 0 || quota_bytes < 0 {
            return Err(invariant("keep_days and quota_bytes must be >= 0"));
        }
        Ok(Self {
            keep_days,
            quota_bytes,
        })
    }

    #[must_use]
    pub fn over(&self, used_bytes: i64) -> bool {
        self.quota_bytes > 0 && used_bytes > self.quota_bytes
    }

    /// Finished clips, and footage a scan left behind over a day ago.
    #[must_use]
    pub fn is_deletable(&self, clip: &StoredClip, now: Timestamp) -> bool {
        let status = clip.status.as_str();
        if !DELETABLE_STATUSES.contains(&status) || PROTECTED_STATUSES.contains(&status) {
            return false;
        }
        status != LEFTOVER || now.duration_since(clip.finished_at) >= LEFTOVER_GRACE
    }

    /// Deletable clips, oldest first: every expired one, then more while over the limit.
    #[must_use]
    pub fn clips_to_delete(
        &self,
        clips: &[StoredClip],
        used_bytes: i64,
        now: Timestamp,
    ) -> Vec<StoredClip> {
        let mut deletable: Vec<&StoredClip> =
            clips.iter().filter(|c| self.is_deletable(c, now)).collect();
        deletable.sort_by(|a, b| (a.finished_at, &a.clip_id).cmp(&(b.finished_at, &b.clip_id)));
        let mut remaining = used_bytes;
        let mut chosen = Vec::new();
        for clip in deletable {
            if !self.expired(clip, now) && !self.over(remaining) {
                continue; // kept; a younger one may still be expired (leftover footage)
            }
            remaining = remaining.saturating_sub(clip.size_bytes);
            chosen.push(clip.clone());
        }
        chosen
    }

    /// Leftover footage is never needed again: it goes once past its grace day, which
    /// [`StoragePolicy::is_deletable`] already waited for.
    fn expired(&self, clip: &StoredClip, now: Timestamp) -> bool {
        if clip.status == LEFTOVER {
            return true;
        }
        let keep = SignedDuration::from_secs(self.keep_days.saturating_mul(86_400));
        self.keep_days > 0 && now.duration_since(clip.finished_at) >= keep
    }
}

fn invariant(message: &str) -> DomainError {
    DomainError::Invariant(message.to_owned())
}

#[cfg(test)]
mod tests;
