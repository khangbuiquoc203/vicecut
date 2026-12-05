//! `TimeWindow` of `domain/models.py`: a checked span on the stream timeline.

use crate::errors::DomainError;
use crate::python_text::py_float_repr;

/// The longest span a [`TimeWindow`] may cover.
pub const MAX_WINDOW_SECONDS: f64 = 180.0;

/// A span on the stream timeline. Invariant: 0 <= start < end and length <= 180 s.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TimeWindow {
    start: f64,
    end: f64,
}

impl TimeWindow {
    /// # Errors
    /// `DomainError::Invariant` for a window that starts before 0, ends before it starts or is
    /// longer than [`MAX_WINDOW_SECONDS`]. The checks are Python's, so a NaN end passes. Python
    /// prints bounds given as `int` without the `.0`; Rust only carries floats.
    pub fn new(start: f64, end: f64) -> Result<Self, DomainError> {
        let window = Self { start, end };
        if start < 0.0 || end <= start {
            let (start, end) = (py_float_repr(start), py_float_repr(end));
            return Err(DomainError::Invariant(format!(
                "invalid window [{start}, {end}]"
            )));
        }
        if window.duration() > MAX_WINDOW_SECONDS {
            return Err(DomainError::Invariant(format!(
                "window too long: {:.1}s",
                window.duration()
            )));
        }
        Ok(window)
    }

    #[must_use]
    pub fn start(&self) -> f64 {
        self.start
    }

    #[must_use]
    pub fn end(&self) -> f64 {
        self.end
    }

    #[must_use]
    pub fn duration(&self) -> f64 {
        self.end - self.start
    }

    #[must_use]
    pub fn overlaps(&self, other: &Self) -> bool {
        self.start < other.end && other.start < self.end
    }
}
