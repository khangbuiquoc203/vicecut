//! Remaining-time estimate: an exponentially weighted moving average of progress speed
//! (`domain/eta.py`).
//!
//! Not enough data (fewer than `MIN_SAMPLES` samples or less than `MIN_SECONDS` of history)
//! means `None`: better no number than an invented one.

pub const MIN_SAMPLES: u32 = 3;
pub const MIN_SECONDS: f64 = 5.0;
/// Less than 1 % done is too little to extrapolate from.
pub const MIN_PROGRESS: f64 = 0.01;
/// A longer answer is noise, not a forecast.
pub const MAX_ETA_S: f64 = 24.0 * 3600.0;
pub const ALPHA: f64 = 0.3;

/// Speed in fraction per second. `observe` returns a new estimate.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct SpeedEstimate {
    samples: u32,
    first_t: f64,
    last_t: f64,
    last_fraction: f64,
    speed: Option<f64>,
    first_fraction: f64,
}

/// Python's `max(a, b)`: `a` unless `b` compares greater, so a NaN `a` stays NaN.
fn py_max(a: f64, b: f64) -> f64 {
    if b > a { b } else { a }
}

impl SpeedEstimate {
    #[must_use]
    pub fn observe(&self, t: f64, fraction: f64) -> Self {
        if self.samples == 0 {
            return Self {
                samples: 1,
                first_t: t,
                last_t: t,
                last_fraction: fraction,
                speed: None,
                first_fraction: fraction,
            };
        }
        let elapsed = t - self.last_t;
        if elapsed <= 0.0 {
            return *self;
        }
        let instant = py_max(fraction - self.last_fraction, 0.0) / elapsed;
        let speed = self
            .speed
            .map_or(instant, |old| ALPHA * instant + (1.0 - ALPHA) * old);
        Self {
            samples: self.samples + 1,
            last_t: t,
            last_fraction: fraction,
            speed: Some(speed),
            ..*self
        }
    }

    #[must_use]
    pub fn samples(&self) -> u32 {
        self.samples
    }

    #[must_use]
    pub fn speed(&self) -> Option<f64> {
        self.speed
    }

    #[must_use]
    pub fn reliable(&self) -> bool {
        self.samples >= MIN_SAMPLES
            && self.last_t - self.first_t >= MIN_SECONDS
            && self.last_fraction - self.first_fraction >= MIN_PROGRESS
            && self.speed.is_some_and(|s| s > 0.0)
    }

    #[must_use]
    pub fn seconds_left(&self, fraction: f64) -> Option<f64> {
        let speed = self.speed.filter(|_| self.reliable())?;
        let left = py_max(1.0 - fraction, 0.0) / speed;
        (left <= MAX_ETA_S).then_some(left)
    }

    /// How long the whole stage takes at the current speed.
    #[must_use]
    pub fn seconds_total(&self) -> Option<f64> {
        let speed = self.speed.filter(|s| self.reliable() && *s != 0.0)?;
        Some(1.0 / speed).filter(|total| *total <= MAX_ETA_S)
    }
}
