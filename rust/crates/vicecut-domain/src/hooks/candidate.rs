//! A checked hook candidate (`HookCandidate` of `domain/hooks.py`).

use super::HookKind;
use crate::errors::DomainError;
use crate::python_text::{py_float_repr, py_strip};

/// What a [`HookCandidate`] is made from.
#[derive(Clone, Debug, PartialEq)]
pub struct HookCandidateFields {
    pub text: String,
    pub kind: HookKind,
    pub source_quote: Option<String>,
    pub quote_start_s: Option<f64>,
    pub humor_score: f64,
    pub reason: String,
}

impl HookCandidateFields {
    /// A candidate with Python's defaults: no quote, a score of 0, no reason.
    #[must_use]
    pub fn new(text: &str, kind: HookKind) -> Self {
        Self {
            text: text.to_owned(),
            kind,
            source_quote: None,
            quote_start_s: None,
            humor_score: 0.0,
            reason: String::new(),
        }
    }
}

/// A checked hook candidate: some text, a score in [0, 10], and the quote a QUOTE hook quotes.
#[derive(Clone, Debug, PartialEq)]
pub struct HookCandidate {
    fields: HookCandidateFields,
}

impl TryFrom<HookCandidateFields> for HookCandidate {
    type Error = DomainError;

    /// The score is printed as a float: Python prints an `int` score given as an `int` without
    /// the `.0`, but Rust only carries floats.
    fn try_from(fields: HookCandidateFields) -> Result<Self, DomainError> {
        let score = fields.humor_score;
        let quoted = fields.source_quote.as_deref().map_or("", py_strip);
        let refusal = if py_strip(&fields.text).is_empty() {
            Some("hook text is empty".to_owned())
        } else if !(0.0..=10.0).contains(&score) {
            Some(format!(
                "humor_score out of range: {}",
                py_float_repr(score)
            ))
        } else if fields.kind == HookKind::Quote && quoted.is_empty() {
            Some("a QUOTE hook needs its source_quote".to_owned())
        } else {
            None
        };
        match refusal {
            Some(message) => Err(DomainError::Invariant(message)),
            None => Ok(Self { fields }),
        }
    }
}

impl HookCandidate {
    /// The same candidate with a new score and reason.
    ///
    /// # Errors
    /// `DomainError::Invariant` when `score` is outside [0, 10].
    pub fn with_score(&self, score: f64, reason: &str) -> Result<Self, DomainError> {
        Self::try_from(HookCandidateFields {
            humor_score: score,
            reason: reason.to_owned(),
            ..self.fields.clone()
        })
    }

    #[must_use]
    pub fn text(&self) -> &str {
        &self.fields.text
    }

    #[must_use]
    pub fn kind(&self) -> HookKind {
        self.fields.kind
    }

    #[must_use]
    pub fn source_quote(&self) -> Option<&str> {
        self.fields.source_quote.as_deref()
    }

    #[must_use]
    pub fn quote_start_s(&self) -> Option<f64> {
        self.fields.quote_start_s
    }

    #[must_use]
    pub fn humor_score(&self) -> f64 {
        self.fields.humor_score
    }

    #[must_use]
    pub fn reason(&self) -> &str {
        &self.fields.reason
    }
}
