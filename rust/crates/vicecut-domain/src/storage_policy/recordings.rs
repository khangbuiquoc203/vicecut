//! Live recordings and when to delete them (`domain/storage_policy.py`).

use std::collections::HashSet;

use jiff::{SignedDuration, Timestamp};

use super::invariant;
use crate::errors::DomainError;

/// A live recording directory (all runs of one video) and its last write.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct StoredRecording {
    video_id: String,
    last_activity_at: Timestamp,
    size_bytes: i64,
}

impl StoredRecording {
    /// # Errors
    /// `DomainError::Invariant` for an empty id or a negative size.
    pub fn new(
        video_id: &str,
        last_activity_at: Timestamp,
        size_bytes: i64,
    ) -> Result<Self, DomainError> {
        if video_id.is_empty() {
            return Err(invariant("video_id is required"));
        }
        if size_bytes < 0 {
            return Err(invariant("size_bytes must be >= 0"));
        }
        Ok(Self {
            video_id: video_id.to_owned(),
            last_activity_at,
            size_bytes,
        })
    }

    #[must_use]
    pub fn video_id(&self) -> &str {
        &self.video_id
    }

    #[must_use]
    pub fn last_activity_at(&self) -> Timestamp {
        self.last_activity_at
    }

    #[must_use]
    pub fn size_bytes(&self) -> i64 {
        self.size_bytes
    }
}

/// Delete a live recording once its session ended more than `grace` ago.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct RecordingRetention {
    grace: SignedDuration,
}

impl Default for RecordingRetention {
    fn default() -> Self {
        Self {
            grace: SignedDuration::from_hours(1),
        }
    }
}

impl RecordingRetention {
    /// # Errors
    /// `DomainError::Invariant` for a negative grace.
    pub fn new(grace: SignedDuration) -> Result<Self, DomainError> {
        if grace.is_negative() {
            return Err(invariant("grace must be >= 0"));
        }
        Ok(Self { grace })
    }

    #[must_use]
    pub fn recordings_to_delete(
        &self,
        recordings: &[StoredRecording],
        active_video_ids: &HashSet<String>,
        now: Timestamp,
    ) -> Vec<StoredRecording> {
        let ended = |r: &&StoredRecording| now.duration_since(r.last_activity_at) >= self.grace;
        let idle = |r: &&StoredRecording| !active_video_ids.contains(&r.video_id);
        recordings
            .iter()
            .filter(idle)
            .filter(ended)
            .cloned()
            .collect()
    }
}
