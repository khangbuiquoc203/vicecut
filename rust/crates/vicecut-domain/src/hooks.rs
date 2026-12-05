//! The on-screen hook title shown in the first seconds of a clip (`domain/hooks.py`).
//!
//! A hook is either a verbatim QUOTE of the streamer's funniest line or a CREATIVE title written
//! from the whole moment. Several candidates are generated, checked by the hook policy, and the
//! best one is chosen here according to a [`HookStrategy`].

use std::sync::LazyLock;

use regex::Regex;

use crate::errors::DomainError;
use crate::python_math::{py_max, py_min};
use crate::python_text::py_split;

mod candidate;

pub use candidate::{HookCandidate, HookCandidateFields};

/// The text between the first pair of quotation marks, straight or curly.
static QUOTED: LazyLock<Regex> = LazyLock::new(|| {
    #[expect(
        clippy::expect_used,
        reason = "a constant pattern, compiled by every test run"
    )]
    Regex::new(r#"["“](.+?)["”]"#).expect("the quotation pattern compiles")
});
/// A line may break after these: a natural pause.
const BREAK_AFTER: [char; 8] = [',', '.', '!', '?', '…', ':', '”', '"'];
/// Characters of imbalance worth paying to break at a natural pause.
const PUNCTUATION_BONUS: i64 = 6;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HookKind {
    Quote,
    Creative,
}

impl HookKind {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Quote => "quote",
            Self::Creative => "creative",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HookStrategy {
    /// The funniest candidate.
    Auto,
    /// A quote unless a creative title is clearly (more than 1 point) funnier.
    QuoteFirst,
    /// Creative titles only (quotes if nothing else is left).
    Creative,
}

impl HookStrategy {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Auto => "auto",
            Self::QuoteFirst => "quote_first",
            Self::Creative => "creative",
        }
    }
}

/// The chosen hook plus everything considered, for logs and the evaluation report.
#[derive(Clone, Debug, PartialEq)]
pub struct HookDecision {
    pub chosen: HookCandidate,
    pub candidates: Vec<HookCandidate>,
    /// `(text, reason)` of each refused candidate.
    pub rejected: Vec<(String, String)>,
}

/// The hook to show, by `strategy`.
///
/// # Errors
/// `DomainError::NoHookCandidate` when there is nothing to choose from.
pub fn choose_hook(
    candidates: &[HookCandidate],
    strategy: HookStrategy,
) -> Result<&HookCandidate, DomainError> {
    let of_kind = |kind| candidates.iter().filter(move |c| c.kind() == kind);
    let best_creative = funniest(of_kind(HookKind::Creative));
    if strategy == HookStrategy::Creative
        && let Some(creative) = best_creative
    {
        return Ok(creative);
    }
    if strategy == HookStrategy::QuoteFirst
        && let Some(quote) = funniest(of_kind(HookKind::Quote))
        && best_creative.is_none_or(|c| c.humor_score() - quote.humor_score() <= 1.0)
    {
        return Ok(quote);
    }
    funniest(candidates.iter())
        .ok_or_else(|| DomainError::NoHookCandidate("no hook candidate to choose from".into()))
}

/// At most two balanced lines, preferably split after punctuation, never leaving a single word
/// alone on the second line (a text that cannot be split that way stays on one line). Lengths
/// count code points, as Python's `len` does.
#[must_use]
pub fn wrap_hook(text: &str, max_chars_per_line: usize) -> Vec<String> {
    let words: Vec<&str> = py_split(text).collect();
    if text.chars().count() <= max_chars_per_line || words.len() < 3 {
        return vec![text.to_owned()];
    }
    let best = (1..words.len() - 1)
        .min_by_key(|&i| break_cost(&words, i))
        .unwrap_or(1);
    vec![words[..best].join(" "), words[best..].join(" ")]
}

/// How long the hook stays on screen, as [`hook_display_seconds`] reads it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HookTiming {
    pub minimum: f64,
    pub chars_per_second: f64,
    pub maximum: f64,
}

impl Default for HookTiming {
    fn default() -> Self {
        Self {
            minimum: 2.5,
            chars_per_second: 15.0,
            maximum: 4.0,
        }
    }
}

/// Long enough to read the whole hook, never shorter than the minimum or longer than the maximum.
///
/// # Errors
/// `DomainError::Invariant` for a reading speed of 0, where Python divides by zero.
pub fn hook_display_seconds(text: &str, timing: HookTiming) -> Result<f64, DomainError> {
    if timing.chars_per_second == 0.0 {
        return Err(DomainError::Invariant(
            "a reading speed of 0 characters a second never shows the hook".into(),
        ));
    }
    let reading = count_as_f64(text.chars().count()) / timing.chars_per_second;
    Ok(py_min(py_max(timing.minimum, reading), timing.maximum))
}

/// The text between the first pair of quotation marks ("" when the hook quotes nothing).
#[must_use]
pub fn quoted_part(text: &str) -> &str {
    QUOTED
        .captures(text)
        .and_then(|found| found.get(1))
        .map_or("", |part| part.as_str())
}

/// The longer of the two lines, less a bonus for breaking after punctuation.
fn break_cost(words: &[&str], at: usize) -> i64 {
    let length =
        |part: &[&str]| part.iter().map(|w| w.chars().count()).sum::<usize>() + part.len() - 1;
    let longest = length(&words[..at]).max(length(&words[at..]));
    let pause = words[at - 1].ends_with(BREAK_AFTER);
    i64::try_from(longest).unwrap_or(i64::MAX) - if pause { PUNCTUATION_BONUS } else { 0 }
}

/// The highest score; the first one wins a tie, as Python's `max` does.
fn funniest<'a>(candidates: impl Iterator<Item = &'a HookCandidate>) -> Option<&'a HookCandidate> {
    candidates.fold(None, |best, c| match best {
        Some(b) if c.humor_score() <= b.humor_score() => Some(b),
        _ => Some(c),
    })
}

/// A character count as a float, exact up to 2^53 characters.
fn count_as_f64(count: usize) -> f64 {
    #[expect(
        clippy::cast_precision_loss,
        reason = "no text is 2^53 characters long"
    )]
    let count = count as f64;
    count
}

#[cfg(test)]
mod tests;
