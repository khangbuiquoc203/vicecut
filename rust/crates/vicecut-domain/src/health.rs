//! System health (`domain/health.py`): what a check reports, how bad a failure is, and how to fix
//! it per platform.

use jiff::Timestamp;

use crate::errors::DomainError;
use crate::python_text::py_strip;

/// How much a failing check matters.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Severity {
    /// ViceCut cannot work until this is fixed.
    Blocker,
    /// Works, but worse or at risk.
    Warning,
    /// Worth knowing.
    Info,
}

impl Severity {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Blocker => "blocker",
            Self::Warning => "warning",
            Self::Info => "info",
        }
    }
}

/// What the UI shows. A passing check is always `Ok`; the order is from best to worst.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub enum HealthState {
    Ok,
    Info,
    Warning,
    Blocker,
}

impl HealthState {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Ok => "ok",
            Self::Info => "info",
            Self::Warning => "warning",
            Self::Blocker => "blocker",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Platform {
    Windows,
    Macos,
    Linux,
    Docker,
}

impl Platform {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Windows => "windows",
            Self::Macos => "macos",
            Self::Linux => "linux",
            Self::Docker => "docker",
        }
    }
}

/// The same fix worded for each platform; `general` covers the ones left blank.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct FixHints {
    pub general: String,
    pub windows: String,
    pub macos: String,
    pub linux: String,
    pub docker: String,
}

impl FixHints {
    #[must_use]
    pub fn for_platform(&self, platform: Platform) -> &str {
        let worded = match platform {
            Platform::Windows => &self.windows,
            Platform::Macos => &self.macos,
            Platform::Linux => &self.linux,
            Platform::Docker => &self.docker,
        };
        if worded.is_empty() {
            &self.general
        } else {
            worded
        }
    }
}

/// What a [`CheckResult`] is made from; `CheckResult::try_from` checks it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CheckResultFields {
    pub check_id: String,
    pub title: String,
    pub severity: Severity,
    pub passed: bool,
    pub detail: String,
    pub fix_hint: String,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CheckResult {
    fields: CheckResultFields,
}

impl TryFrom<CheckResultFields> for CheckResult {
    type Error = DomainError;

    fn try_from(fields: CheckResultFields) -> Result<Self, DomainError> {
        if py_strip(&fields.check_id).is_empty() || py_strip(&fields.title).is_empty() {
            return Err(DomainError::Invariant(
                "a health result needs an id and a title".to_owned(),
            ));
        }
        Ok(Self { fields })
    }
}

impl CheckResult {
    #[must_use]
    pub fn fields(&self) -> &CheckResultFields {
        &self.fields
    }

    #[must_use]
    pub fn state(&self) -> HealthState {
        if self.fields.passed {
            return HealthState::Ok;
        }
        match self.fields.severity {
            Severity::Blocker => HealthState::Blocker,
            Severity::Warning => HealthState::Warning,
            Severity::Info => HealthState::Info,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct HealthReport {
    pub checked_at: Timestamp,
    pub results: Vec<CheckResult>,
}

impl HealthReport {
    #[must_use]
    pub fn overall(&self) -> HealthState {
        overall_state(&self.results)
    }

    /// False while any blocker is open.
    #[must_use]
    pub fn can_start(&self) -> bool {
        self.overall() != HealthState::Blocker
    }
}

/// The worst state among the results; `Ok` when there are none.
#[must_use]
pub fn overall_state<'a>(results: impl IntoIterator<Item = &'a CheckResult>) -> HealthState {
    results
        .into_iter()
        .map(CheckResult::state)
        .max()
        .unwrap_or(HealthState::Ok)
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/health/test_health_checks.py` (the domain part).
    use super::*;

    fn result(severity: Severity, passed: bool) -> CheckResult {
        CheckResult::try_from(CheckResultFields {
            check_id: "c".into(),
            title: "Check".into(),
            severity,
            passed,
            detail: "detail".into(),
            fix_hint: String::new(),
        })
        .expect("an id and a title")
    }

    #[test]
    fn a_passing_check_is_ok_whatever_its_severity() {
        for severity in [Severity::Blocker, Severity::Warning, Severity::Info] {
            assert_eq!(result(severity, true).state(), HealthState::Ok);
        }
    }

    #[test]
    fn a_failing_check_shows_its_severity() {
        for severity in [Severity::Blocker, Severity::Warning, Severity::Info] {
            assert_eq!(result(severity, false).state().as_str(), severity.as_str());
        }
    }

    #[test]
    fn overall_is_the_worst_state() {
        let ok = result(Severity::Blocker, true);
        let info = result(Severity::Info, false);
        let warn = result(Severity::Warning, false);
        let block = result(Severity::Blocker, false);
        assert_eq!(overall_state([]), HealthState::Ok);
        assert_eq!(overall_state([&ok, &info]), HealthState::Info);
        assert_eq!(overall_state([&ok, &info, &warn]), HealthState::Warning);
        assert_eq!(overall_state([&warn, &block, &ok]), HealthState::Blocker);
    }

    #[test]
    fn can_start_only_without_blockers() {
        let report = |severity| HealthReport {
            checked_at: Timestamp::UNIX_EPOCH,
            results: vec![result(severity, false)],
        };
        assert!(report(Severity::Warning).can_start());
        assert!(!report(Severity::Blocker).can_start());
    }

    #[test]
    fn hints_fall_back_to_the_general_text() {
        let hints = FixHints {
            general: "generic".into(),
            windows: "win".into(),
            ..FixHints::default()
        };
        assert_eq!(hints.for_platform(Platform::Windows), "win");
        assert_eq!(hints.for_platform(Platform::Linux), "generic");
    }

    #[test]
    fn a_result_needs_an_id_and_title() {
        let mut fields = result(Severity::Info, true).fields().clone();
        fields.check_id = " \x1c".into();
        assert!(CheckResult::try_from(fields).is_err());
    }
}
