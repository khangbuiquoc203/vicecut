//! What a moment source reports about one video (`domain/signals.py`): peaks on its timeline,
//! and how far to trust them.
//!
//! Five sources exist (chat replay, timestamps in comments, YouTube's "Most replayed" heatmap,
//! audio loudness, speech). Each one returns a `SourceSignal`; `regions` combines them.

use crate::errors::DomainError;
use crate::python_math::{py_max, py_min};
use crate::python_text::py_float_repr;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub enum SourceName {
    Chat,
    Comments,
    Heatmap,
    Loudness,
    /// What the streamer says, for videos without a chat replay.
    Speech,
}

impl SourceName {
    pub const ALL: [Self; 5] = [
        Self::Chat,
        Self::Comments,
        Self::Heatmap,
        Self::Loudness,
        Self::Speech,
    ];

    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Chat => "chat",
            Self::Comments => "comments",
            Self::Heatmap => "heatmap",
            Self::Loudness => "loudness",
            Self::Speech => "speech",
        }
    }
}

/// A point of interest: `strength` is 0-1 on the source's own scale; `detail` carries
/// source-specific numbers worth keeping (the heatmap value, how many comments pointed here), in
/// the order they were given, as a Python `dict` keeps them.
#[derive(Clone, Debug, PartialEq)]
pub struct SignalPeak {
    center_s: f64,
    strength: f64,
    detail: Vec<(String, f64)>,
}

impl SignalPeak {
    /// A repeated key keeps its first place and its last value, as in a Python `dict`.
    ///
    /// # Errors
    /// `DomainError::Invariant` for a negative time or a strength outside 0-1.
    pub fn new(
        center_s: f64,
        strength: f64,
        detail: impl IntoIterator<Item = (String, f64)>,
    ) -> Result<Self, DomainError> {
        if center_s < 0.0 || !(0.0..=1.0).contains(&strength) {
            return Err(DomainError::Invariant(format!(
                "bad signal peak: {}s, strength {}",
                py_float_repr(center_s),
                py_float_repr(strength)
            )));
        }
        let mut kept: Vec<(String, f64)> = Vec::new();
        for (key, value) in detail {
            match kept.iter_mut().find(|(k, _)| *k == key) {
                Some(entry) => entry.1 = value,
                None => kept.push((key, value)),
            }
        }
        Ok(Self {
            center_s,
            strength,
            detail: kept,
        })
    }

    #[must_use]
    pub fn center_s(&self) -> f64 {
        self.center_s
    }

    #[must_use]
    pub fn strength(&self) -> f64 {
        self.strength
    }

    #[must_use]
    pub fn detail(&self) -> &[(String, f64)] {
        &self.detail
    }
}

/// The answer of one source. No peaks and a `note` means the source was skipped (and why).
#[derive(Clone, Debug, PartialEq)]
pub struct SourceSignal {
    source: SourceName,
    peaks: Vec<SignalPeak>,
    confidence: f64,
    note: String,
}

impl SourceSignal {
    /// # Errors
    /// `DomainError::Invariant` for a confidence outside 0-1.
    pub fn new(
        source: SourceName,
        peaks: Vec<SignalPeak>,
        confidence: f64,
        note: String,
    ) -> Result<Self, DomainError> {
        if !(0.0..=1.0).contains(&confidence) {
            return Err(DomainError::Invariant(format!(
                "confidence out of range: {}",
                py_float_repr(confidence)
            )));
        }
        Ok(Self {
            source,
            peaks,
            confidence,
            note,
        })
    }

    #[must_use]
    pub fn available(&self) -> bool {
        !self.peaks.is_empty() && self.confidence > 0.0
    }

    #[must_use]
    pub fn source(&self) -> SourceName {
        self.source
    }

    #[must_use]
    pub fn peaks(&self) -> &[SignalPeak] {
        &self.peaks
    }

    #[must_use]
    pub fn confidence(&self) -> f64 {
        self.confidence
    }

    #[must_use]
    pub fn note(&self) -> &str {
        &self.note
    }
}

/// One bucket of YouTube's "Most replayed" curve (`value` normalised to 0-1).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HeatPoint {
    pub start_s: f64,
    pub end_s: f64,
    pub value: f64,
}

/// Python's `min(max(value, 0.0), 1.0)`: a NaN stays NaN.
#[must_use]
pub fn clamp01(value: f64) -> f64 {
    py_min(py_max(value, 0.0), 1.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn peak(center_s: f64) -> SignalPeak {
        SignalPeak::new(center_s, 0.8, []).expect("a valid peak")
    }

    #[test]
    fn a_peak_is_on_the_timeline_with_a_share_for_strength() {
        assert!(SignalPeak::new(-0.5, 0.5, []).is_err());
        assert!(SignalPeak::new(1.0, 1.000_000_1, []).is_err());
        assert_eq!(peak(12.5).center_s(), 12.5);
    }

    #[test]
    fn detail_keeps_the_first_place_and_the_last_value_of_a_key() {
        let detail = [("b".into(), 1.0), ("a".into(), 2.0), ("b".into(), 3.0)];
        let p = SignalPeak::new(1.0, 0.5, detail).expect("a valid peak");
        assert_eq!(p.detail(), [("b".to_owned(), 3.0), ("a".to_owned(), 2.0)]);
    }

    #[test]
    fn a_source_is_available_with_peaks_and_some_confidence() {
        let signal = |peaks, confidence| {
            SourceSignal::new(SourceName::Chat, peaks, confidence, String::new())
                .expect("a valid confidence")
        };
        assert!(signal(vec![peak(1.0)], 0.5).available());
        assert!(!signal(vec![peak(1.0)], 0.0).available());
        assert!(!signal(vec![], 1.0).available());
        assert!(SourceSignal::new(SourceName::Speech, vec![], 1.01, String::new()).is_err());
    }

    #[test]
    fn clamp01_keeps_a_share() {
        assert_eq!([-1.0, 0.3, 1.7].map(clamp01), [0.0, 0.3, 1.0],);
        assert!(clamp01(f64::NAN).is_nan());
        assert_eq!(SourceName::Speech.as_str(), "speech");
    }
}
