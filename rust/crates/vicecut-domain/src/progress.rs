//! Multi-stage job progress, as value objects (`domain/progress.py`).
//!
//! A job is a list of stages with weights. [`JobProgress::overall`] is the weighted mean of the
//! stage fractions, leaving skipped stages out (their weight is shared out again). Each change
//! returns a new object. Time never comes from a clock here; callers pass `at`.

use jiff::Timestamp;

use crate::errors::DomainError;
use crate::python_math::{py_max, py_min};
use crate::python_text::py_strip;

mod job;
mod metrics;
mod stage;

pub use job::{JobProgress, JobProgressFields};
pub use metrics::{
    BYTES_DONE, BYTES_PER_S, BYTES_TOTAL, MESSAGES, Metrics, SECONDS_DONE, SECONDS_TOTAL, SPEED_X,
};
pub use stage::{StageProgress, StageProgressFields};

/// Log lines kept per job.
pub const JOB_LOG_LIMIT: usize = 200;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum StageStatus {
    Pending,
    Running,
    Done,
    Skipped,
    Failed,
}

impl StageStatus {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Pending => "pending",
            Self::Running => "running",
            Self::Done => "done",
            Self::Skipped => "skipped",
            Self::Failed => "failed",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ItemStatus {
    Pending,
    Running,
    Done,
    Rejected,
    Failed,
    Skipped,
}

impl ItemStatus {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Pending => "pending",
            Self::Running => "running",
            Self::Done => "done",
            Self::Rejected => "rejected",
            Self::Failed => "failed",
            Self::Skipped => "skipped",
        }
    }
}

/// A stage a kind of job declares up front.
#[derive(Clone, Debug, PartialEq)]
pub struct StagePlan {
    key: String,
    weight: f64,
}

impl StagePlan {
    /// # Errors
    /// `DomainError::Invariant` for a blank key or a weight of 0 or less (a NaN passes, as in
    /// Python).
    pub fn new(key: &str, weight: f64) -> Result<Self, DomainError> {
        if py_strip(key).is_empty() || weight <= 0.0 {
            return Err(DomainError::Invariant(
                "a stage needs a key and a positive weight".into(),
            ));
        }
        Ok(Self {
            key: key.to_owned(),
            weight,
        })
    }
}

/// One unit of a multi-clip job (a candidate moment).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ItemProgress {
    pub key: String,
    pub label: String,
    pub status: ItemStatus,
    pub clip_id: Option<String>,
    pub reason: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct JobLogLine {
    pub at: Timestamp,
    pub message: String,
}

/// Into [0, 1] the way Python's `min(max(value, 0.0), 1.0)` does: a NaN stays a NaN.
fn clamp(value: f64) -> f64 {
    py_min(py_max(value, 0.0), 1.0)
}

#[cfg(test)]
mod tests;
