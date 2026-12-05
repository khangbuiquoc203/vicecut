//! Engine lifecycle states and the transitions allowed between them (`domain/engine.py`).
//!
//! `EngineController` (application) wraps the runner and asks this table before every change.

use std::fmt;

use crate::errors::DomainError;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum EngineState {
    Stopped,
    Starting,
    Running,
    Stopping,
    Error,
}

impl EngineState {
    pub const ALL: [Self; 5] = [
        Self::Stopped,
        Self::Starting,
        Self::Running,
        Self::Stopping,
        Self::Error,
    ];

    /// The value Python stores and the API sends.
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Stopped => "stopped",
            Self::Starting => "starting",
            Self::Running => "running",
            Self::Stopping => "stopping",
            Self::Error => "error",
        }
    }

    /// The states this one may move to (`ENGINE_TRANSITIONS`).
    #[must_use]
    pub fn targets(self) -> &'static [Self] {
        match self {
            Self::Stopped => &[Self::Starting],
            Self::Starting => &[Self::Running, Self::Stopping, Self::Error],
            Self::Running => &[Self::Stopping, Self::Error],
            Self::Stopping => &[Self::Stopped, Self::Error],
            // From Error the user either retries (start again) or acknowledges (back to stopped).
            Self::Error => &[Self::Starting, Self::Stopped],
        }
    }
}

impl fmt::Display for EngineState {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

#[must_use]
pub fn can_transition(current: EngineState, target: EngineState) -> bool {
    current.targets().contains(&target)
}

/// `target` if the move is allowed.
///
/// # Errors
/// `DomainError::InvalidTransition` (Python's `EngineTransitionError`, HTTP 409) otherwise.
pub fn transition(current: EngineState, target: EngineState) -> Result<EngineState, DomainError> {
    if can_transition(current, target) {
        Ok(target)
    } else {
        Err(DomainError::InvalidTransition(format!(
            "engine cannot go from {current} to {target}"
        )))
    }
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/domain/test_engine.py`. The random walk of the Python test
    //! becomes a check of all 25 pairs against the table.
    use super::EngineState::{Error, Running, Starting, Stopped, Stopping};
    use super::*;

    #[test]
    fn normal_lifecycle() {
        let mut state = Stopped;
        for target in [Starting, Running, Stopping, Stopped] {
            state = transition(state, target).expect("an allowed step");
        }
        assert_eq!(state, Stopped);
    }

    #[test]
    fn cannot_run_without_starting() {
        assert_eq!(
            transition(Stopped, Running),
            Err(DomainError::InvalidTransition(
                "engine cannot go from stopped to running".into()
            ))
        );
    }

    #[test]
    fn error_can_restart_or_reset() {
        assert!(can_transition(Error, Starting));
        assert!(can_transition(Error, Stopped));
    }

    #[test]
    fn any_active_state_can_fail() {
        for state in [Starting, Running, Stopping] {
            assert_eq!(transition(state, Error), Ok(Error));
        }
    }

    #[test]
    fn every_state_has_an_exit() {
        assert!(EngineState::ALL.iter().all(|s| !s.targets().is_empty()));
    }

    #[test]
    fn every_pair_follows_the_table() {
        for current in EngineState::ALL {
            for target in EngineState::ALL {
                let allowed = current.targets().contains(&target);
                assert_eq!(can_transition(current, target), allowed);
                assert_eq!(transition(current, target).is_ok(), allowed);
            }
        }
    }
}
