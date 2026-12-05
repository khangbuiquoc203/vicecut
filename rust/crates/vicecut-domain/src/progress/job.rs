//! The progress of a whole job (`JobProgress` of `domain/progress.py`).

use std::collections::HashSet;

use jiff::Timestamp;

use super::{ItemProgress, StagePlan, StageProgress, StageStatus, clamp};
use crate::errors::DomainError;
use crate::python_math::py_sum;

/// What a [`JobProgress`] is made from (the stored form reads back through this).
#[derive(Clone, Debug, PartialEq)]
pub struct JobProgressFields {
    pub stages: Vec<StageProgress>,
    pub started_at: Timestamp,
    pub updated_at: Timestamp,
    pub current_stage: Option<String>,
    pub eta_s: Option<f64>,
    pub items: Vec<ItemProgress>,
}

impl JobProgressFields {
    #[must_use]
    pub fn new(stages: Vec<StageProgress>, started_at: Timestamp, updated_at: Timestamp) -> Self {
        Self {
            stages,
            started_at,
            updated_at,
            current_stage: None,
            eta_s: None,
            items: Vec::new(),
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct JobProgress {
    f: JobProgressFields,
}

impl TryFrom<JobProgressFields> for JobProgress {
    type Error = DomainError;

    fn try_from(f: JobProgressFields) -> Result<Self, DomainError> {
        let mut keys = HashSet::new();
        if !f.stages.iter().all(|s| keys.insert(s.key())) {
            return Err(DomainError::Invariant("duplicate stage key".into()));
        }
        if let Some(current) = f.current_stage.as_deref().filter(|c| !keys.contains(c)) {
            return Err(DomainError::Invariant(format!(
                "unknown current stage {current}"
            )));
        }
        Ok(Self { f })
    }
}

impl JobProgress {
    /// # Errors
    /// `DomainError::Invariant` when two stages share a key.
    pub fn planned(plan: &[StagePlan], at: Timestamp) -> Result<Self, DomainError> {
        let stages = plan
            .iter()
            .map(|p| StageProgress::new(&p.key, p.weight))
            .collect::<Result<_, _>>()?;
        Self::try_from(JobProgressFields::new(stages, at, at))
    }

    /// The weighted mean of the stages that are not skipped, summed as Python 3.12 sums. Python
    /// keeps `int` weights as integers; integer weights sum to the same value as floats.
    #[must_use]
    pub fn overall(&self) -> f64 {
        let live: Vec<&StageProgress> = self
            .f
            .stages
            .iter()
            .filter(|s| s.status() != StageStatus::Skipped)
            .collect();
        let total = py_sum(&live.iter().map(|s| s.weight()).collect::<Vec<_>>());
        if total <= 0.0 {
            return 1.0;
        }
        clamp(
            py_sum(
                &live
                    .iter()
                    .map(|s| s.weight() * s.counts())
                    .collect::<Vec<_>>(),
            ) / total,
        )
    }

    #[must_use]
    pub fn current(&self) -> Option<&StageProgress> {
        self.current_key().and_then(|key| self.stage(key).ok())
    }

    #[must_use]
    pub fn detail(&self) -> &str {
        self.current().map_or("", StageProgress::detail)
    }

    /// # Errors
    /// `DomainError::Invariant` for a key no stage has.
    pub fn stage(&self, key: &str) -> Result<&StageProgress, DomainError> {
        self.f
            .stages
            .iter()
            .find(|s| s.key() == key)
            .ok_or_else(|| DomainError::Invariant(format!("unknown stage {key}")))
    }

    /// The stage with the same key replaced (an unknown key changes nothing, as in Python).
    #[must_use]
    pub fn with_stage(&self, stage: StageProgress, at: Timestamp) -> Self {
        let mut stages = self.f.stages.clone();
        if let Some(slot) = stages.iter_mut().find(|s| s.key() == stage.key()) {
            *slot = stage;
        }
        Self::kept(JobProgressFields {
            stages,
            updated_at: at,
            ..self.f.clone()
        })
    }

    /// # Errors
    /// `DomainError::Invariant` for an unknown key or a stage that is already over.
    pub fn entering(&self, key: &str, detail: &str, at: Timestamp) -> Result<Self, DomainError> {
        let updated = self.stage(key)?.started(detail)?;
        let entered = self.with_stage(updated, at);
        Ok(Self::kept(JobProgressFields {
            current_stage: Some(key.to_owned()),
            ..entered.f.clone()
        }))
    }

    #[must_use]
    pub fn with_items(&self, items: Vec<ItemProgress>, at: Timestamp) -> Self {
        Self::kept(JobProgressFields {
            items,
            updated_at: at,
            ..self.f.clone()
        })
    }

    #[must_use]
    pub fn with_eta(&self, eta_s: Option<f64>) -> Self {
        Self::kept(JobProgressFields {
            eta_s,
            ..self.f.clone()
        })
    }

    /// The job succeeded: running stages are done, stages that never ran are skipped.
    #[must_use]
    pub fn completed(&self, at: Timestamp) -> Self {
        let stages = self.f.stages.iter().map(settle).collect();
        let f = JobProgressFields {
            stages,
            current_stage: None,
            eta_s: Some(0.0),
            updated_at: at,
            ..self.f.clone()
        };
        Self::kept(f)
    }

    /// The current stage (or the first pending one) failed.
    #[must_use]
    pub fn failing(&self, error: &str, at: Timestamp) -> Self {
        let first_pending = || {
            self.f
                .stages
                .iter()
                .find(|s| s.status() == StageStatus::Pending)
        };
        let key = self
            .current_key()
            .map(str::to_owned)
            .or_else(|| first_pending().map(|s| s.key().to_owned()));
        let Some(stage) = key.as_deref().and_then(|k| self.stage(k).ok()) else {
            return Self::kept(JobProgressFields {
                updated_at: at,
                eta_s: None,
                ..self.f.clone()
            });
        };
        let failed = self.with_stage(stage.failed(error), at);
        Self::kept(JobProgressFields {
            current_stage: key,
            eta_s: None,
            ..failed.f.clone()
        })
    }

    #[must_use]
    pub fn stages(&self) -> &[StageProgress] {
        &self.f.stages
    }

    #[must_use]
    pub fn started_at(&self) -> Timestamp {
        self.f.started_at
    }

    #[must_use]
    pub fn updated_at(&self) -> Timestamp {
        self.f.updated_at
    }

    #[must_use]
    pub fn current_stage(&self) -> Option<&str> {
        self.f.current_stage.as_deref()
    }

    #[must_use]
    pub fn eta_s(&self) -> Option<f64> {
        self.f.eta_s
    }

    #[must_use]
    pub fn items(&self) -> &[ItemProgress] {
        &self.f.items
    }

    /// The current stage's key; Python treats an empty key as none.
    fn current_key(&self) -> Option<&str> {
        self.f
            .current_stage
            .as_deref()
            .filter(|key| !key.is_empty())
    }

    /// A change that keeps the keys and points `current_stage` at a known stage.
    fn kept(f: JobProgressFields) -> Self {
        Self { f }
    }
}

fn settle(stage: &StageProgress) -> StageProgress {
    match stage.status() {
        StageStatus::Pending => stage.skipped().unwrap_or_else(|_| stage.clone()),
        StageStatus::Running => stage.finished(),
        _ => stage.clone(),
    }
}
