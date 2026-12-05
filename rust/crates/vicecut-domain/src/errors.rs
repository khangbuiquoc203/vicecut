//! The error hierarchy shared by every layer (`domain/errors.py`).
//!
//! Python's exception classes become enums: the root `ViceCutError` holds one variant per direct
//! subclass, and `DomainError` and `ExternalServiceError` keep their own subclasses as variants,
//! so the web edge can still map "any external failure" to 502 and a transition to 409.

use thiserror::Error;

use crate::settings_validation::{SettingError, settings_message};

/// Every error ViceCut raises on purpose.
#[derive(Clone, Debug, Error, PartialEq, Eq)]
pub enum ViceCutError {
    /// A plain `ViceCutError`: something went wrong that has no more specific kind.
    #[error("{0}")]
    Unexpected(String),
    #[error(transparent)]
    Domain(#[from] DomainError),
    #[error(transparent)]
    External(#[from] ExternalServiceError),
    /// The caller is not signed in, or the password is wrong.
    #[error("{0}")]
    Authentication(String),
    /// A state-changing request did not carry the session's CSRF token.
    #[error("{0}")]
    Csrf(String),
    /// Too many failed sign-in attempts.
    #[error("too many failed attempts; try again in {retry_after_s} s")]
    RateLimited { retry_after_s: u32 },
    /// Configuration is missing or invalid.
    #[error("{0}")]
    Config(String),
    /// A requested record does not exist.
    #[error("{0}")]
    NotFound(String),
}

/// A business invariant was violated.
#[derive(Clone, Debug, Error, PartialEq, Eq)]
pub enum DomainError {
    /// A plain `DomainError`.
    #[error("{0}")]
    Invariant(String),
    /// A hook candidate breaks the hook policy (length, links, invented quote...).
    #[error("{0}")]
    HookRejected(String),
    /// Nothing usable to build a hook from (no candidates, no transcript).
    #[error("{0}")]
    NoHookCandidate(String),
    /// A state machine refused a command in its current state (HTTP 409 at the web edge).
    #[error("{0}")]
    InvalidTransition(String),
    /// An optimistic-lock version did not match (HTTP 412 at the web edge).
    #[error("{0}")]
    VersionConflict(String),
    /// The data folder is over the storage limit and nothing more may be deleted.
    #[error("{0}")]
    StorageFull(String),
    /// Settings that break the schema, every problem listed (`InvalidSettingsError`).
    #[error("{}", settings_message(.0))]
    InvalidSettings(Vec<SettingError>),
}

/// An external system (YouTube, TikTok, LLM, ffmpeg) failed.
#[derive(Clone, Debug, Error, PartialEq, Eq)]
pub enum ExternalServiceError {
    /// A plain `ExternalServiceError`.
    #[error("{0}")]
    Service(String),
    /// Rendering a clip failed or produced an invalid file.
    #[error("{0}")]
    Render(String),
    /// YouTube wants a signed-in session. ViceCut never bypasses this; the message tells the user
    /// about the opt-in cookies setting.
    #[error("{0}")]
    LoginRequired(String),
    /// Publishing to TikTok failed.
    #[error("{0}")]
    Publish(String),
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_rate_limit_says_when_to_retry_as_python_does() {
        let error = ViceCutError::RateLimited { retry_after_s: 30 };
        assert_eq!(
            error.to_string(),
            "too many failed attempts; try again in 30 s"
        );
    }

    #[test]
    fn subclasses_print_their_own_message() {
        let error = ViceCutError::from(ExternalServiceError::Render("ffmpeg exited 1".into()));
        assert_eq!(error.to_string(), "ffmpeg exited 1");
        let error = ViceCutError::from(DomainError::VersionConflict("version 2 is stale".into()));
        assert_eq!(error.to_string(), "version 2 is stale");
    }

    #[test]
    fn the_kind_survives_the_conversion_to_the_root() {
        let error = ViceCutError::from(DomainError::InvalidTransition("x".into()));
        assert!(matches!(
            error,
            ViceCutError::Domain(DomainError::InvalidTransition(_))
        ));
    }
}
