//! One stage of a job (`StageProgress` of `domain/progress.py`). Every change returns a new,
//! checked stage, as Python's `dataclasses.replace` runs `__post_init__` again.

use super::{Metrics, StageStatus, clamp};
use crate::errors::DomainError;
use crate::python_math::{py_max, py_min};

/// What a [`StageProgress`] is made from (the stored form reads back through this).
#[derive(Clone, Debug, PartialEq)]
pub struct StageProgressFields {
    pub key: String,
    pub weight: f64,
    pub status: StageStatus,
    pub fraction: f64,
    pub detail: String,
    pub items_done: i64,
    pub items_total: Option<i64>,
    pub metrics: Metrics,
    pub error: Option<String>,
}

impl StageProgressFields {
    /// A pending stage with nothing done, as Python's defaults.
    #[must_use]
    pub fn new(key: &str, weight: f64) -> Self {
        Self {
            key: key.to_owned(),
            weight,
            status: StageStatus::Pending,
            fraction: 0.0,
            detail: String::new(),
            items_done: 0,
            items_total: None,
            metrics: Metrics::default(),
            error: None,
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct StageProgress {
    f: StageProgressFields,
}

impl TryFrom<StageProgressFields> for StageProgress {
    type Error = DomainError;

    /// Python's checks, so a NaN weight passes and a NaN fraction does not.
    fn try_from(f: StageProgressFields) -> Result<Self, DomainError> {
        if f.weight <= 0.0 || !(0.0..=1.0).contains(&f.fraction) {
            return Err(invariant(&f.key, "bad weight or fraction"));
        }
        if f.items_done < 0 || f.items_total.is_some_and(|total| total < 0) {
            return Err(invariant(&f.key, "negative item count"));
        }
        Ok(Self { f })
    }
}

impl StageProgress {
    /// # Errors
    /// `DomainError::Invariant` for a weight of 0 or less.
    pub fn new(key: &str, weight: f64) -> Result<Self, DomainError> {
        Self::try_from(StageProgressFields::new(key, weight))
    }

    /// What the stage contributes to the job's overall progress.
    #[must_use]
    pub fn counts(&self) -> f64 {
        if self.f.status == StageStatus::Done {
            1.0
        } else {
            self.f.fraction
        }
    }

    /// Running, with `detail` when one is given.
    ///
    /// # Errors
    /// `DomainError::Invariant` when the stage is already done, skipped or failed.
    pub fn started(&self, detail: &str) -> Result<Self, DomainError> {
        if matches!(
            self.f.status,
            StageStatus::Done | StageStatus::Skipped | StageStatus::Failed
        ) {
            let message = format!("stage {} is already {}", self.f.key, self.f.status.as_str());
            return Err(DomainError::Invariant(message));
        }
        let detail = if detail.is_empty() {
            self.f.detail.clone()
        } else {
            detail.to_owned()
        };
        Ok(Self::kept(StageProgressFields {
            status: StageStatus::Running,
            detail,
            ..self.f.clone()
        }))
    }

    /// Progress never goes backwards: a lower (or NaN) `fraction` is ignored.
    #[must_use]
    pub fn advanced(
        &self,
        fraction: Option<f64>,
        detail: Option<&str>,
        metrics: Option<Metrics>,
    ) -> Self {
        let fraction = fraction.map_or(self.f.fraction, |f| py_max(self.f.fraction, clamp(f)));
        Self::kept(StageProgressFields {
            fraction,
            detail: detail.map_or_else(|| self.f.detail.clone(), str::to_owned),
            metrics: metrics.unwrap_or_else(|| self.f.metrics.clone()),
            ..self.f.clone()
        })
    }

    /// `done` of `total` items; the total never drops below what is done. The share is
    /// `done / total` in floats, exact for counts below 2^53.
    ///
    /// # Errors
    /// `DomainError::Invariant` for a negative count.
    pub fn with_items(&self, done: i64, total: Option<i64>) -> Result<Self, DomainError> {
        let total = total.map(|t| t.max(done));
        let fraction = match total {
            None | Some(0) => self.f.fraction,
            Some(t) => py_max(self.f.fraction, py_min(as_f64(done) / as_f64(t), 1.0)),
        };
        Self::try_from(StageProgressFields {
            items_done: done,
            items_total: total,
            fraction,
            ..self.f.clone()
        })
    }

    /// Done: whatever was handled is the total (3 clips rendered out of 4 moments tried).
    #[must_use]
    pub fn finished(&self) -> Self {
        let items_total = self.f.items_total.map(|_| self.f.items_done);
        Self::kept(StageProgressFields {
            status: StageStatus::Done,
            fraction: 1.0,
            items_total,
            ..self.f.clone()
        })
    }

    /// # Errors
    /// `DomainError::Invariant` unless the stage is still pending.
    pub fn skipped(&self) -> Result<Self, DomainError> {
        if self.f.status != StageStatus::Pending {
            let (key, status) = (&self.f.key, self.f.status.as_str());
            let message = format!("only a pending stage can be skipped, {key} is {status}");
            return Err(DomainError::Invariant(message));
        }
        Ok(Self::kept(StageProgressFields {
            status: StageStatus::Skipped,
            ..self.f.clone()
        }))
    }

    #[must_use]
    pub fn failed(&self, error: &str) -> Self {
        let error = Some(error.to_owned());
        Self::kept(StageProgressFields {
            status: StageStatus::Failed,
            error,
            ..self.f.clone()
        })
    }

    #[must_use]
    pub fn fields(&self) -> &StageProgressFields {
        &self.f
    }

    #[must_use]
    pub fn key(&self) -> &str {
        &self.f.key
    }

    #[must_use]
    pub fn weight(&self) -> f64 {
        self.f.weight
    }

    #[must_use]
    pub fn status(&self) -> StageStatus {
        self.f.status
    }

    #[must_use]
    pub fn fraction(&self) -> f64 {
        self.f.fraction
    }

    #[must_use]
    pub fn detail(&self) -> &str {
        &self.f.detail
    }

    #[must_use]
    pub fn items_total(&self) -> Option<i64> {
        self.f.items_total
    }

    #[must_use]
    pub fn error(&self) -> Option<&str> {
        self.f.error.as_deref()
    }

    /// A change that keeps every check true (the fraction stays in [0, 1], counts unchanged).
    fn kept(f: StageProgressFields) -> Self {
        Self { f }
    }
}

fn invariant(key: &str, problem: &str) -> DomainError {
    DomainError::Invariant(format!("stage {key}: {problem}"))
}

fn as_f64(count: i64) -> f64 {
    #[expect(
        clippy::cast_precision_loss,
        reason = "item counts stay far below 2^53"
    )]
    let count = count as f64;
    count
}
