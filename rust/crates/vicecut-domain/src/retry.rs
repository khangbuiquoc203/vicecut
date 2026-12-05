//! Retry with exponential backoff and jitter, and per-key backoff state (`domain/retry.py`).
//!
//! Pure: callers pass the current time and a random number in [0, 1]; nothing here reads the
//! clock or draws randomness itself. The checks compare the way Python does, so a NaN passes
//! where Python lets it pass (`tests/fixtures/retry.json`).

use jiff::{SignedDuration, Timestamp};

use crate::errors::DomainError;
use crate::python_text::py_float_repr;

/// What a [`RetryPolicy`] is made from; the default is Python's.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RetryPolicyFields {
    pub base_delay_s: f64,
    pub multiplier: f64,
    pub max_delay_s: f64,
    pub max_attempts: u32,
    pub jitter: f64,
}

impl Default for RetryPolicyFields {
    fn default() -> Self {
        Self {
            base_delay_s: 5.0,
            multiplier: 2.0,
            max_delay_s: 300.0,
            max_attempts: 8,
            jitter: 0.2,
        }
    }
}

/// Delay after the n-th consecutive failure: `base * multiplier^(n-1)` capped at `max_delay_s`,
/// spread by ±`jitter` (a fraction) so clients do not retry in lockstep.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct RetryPolicy {
    fields: RetryPolicyFields,
}

impl TryFrom<RetryPolicyFields> for RetryPolicy {
    type Error = DomainError;

    fn try_from(f: RetryPolicyFields) -> Result<Self, DomainError> {
        let refusal = if f.base_delay_s <= 0.0 || f.max_delay_s < f.base_delay_s {
            Some("retry delays must satisfy 0 < base_delay_s <= max_delay_s")
        } else if f.multiplier < 1.0 {
            Some("retry multiplier must be >= 1")
        } else if f.max_attempts < 1 {
            Some("max_attempts must be >= 1")
        } else if !(0.0..=1.0).contains(&f.jitter) {
            Some("jitter must be a fraction in [0, 1]")
        } else {
            None
        };
        match refusal {
            Some(message) => Err(DomainError::Invariant(message.to_owned())),
            None => Ok(Self { fields: f }),
        }
    }
}

impl RetryPolicy {
    /// Seconds to wait after `failures` (at least 1) consecutive failures. `random_unit` in
    /// [0, 1] picks a point in the jitter band; 0.5 is the nominal delay.
    ///
    /// # Errors
    /// `DomainError::Invariant` for no failure yet, a `random_unit` outside [0, 1], or a delay
    /// past the largest float (Python's `OverflowError`).
    pub fn delay_s(&self, failures: u32, random_unit: f64) -> Result<f64, DomainError> {
        if failures < 1 {
            return Err(invariant("delay is defined after at least one failure"));
        }
        if !(0.0..=1.0).contains(&random_unit) {
            return Err(invariant("random_unit must be in [0, 1]"));
        }
        let nominal = self.nominal_delay_s(failures)?;
        let spread = nominal * self.fields.jitter;
        Ok(py_min(
            self.fields.max_delay_s,
            nominal - spread + 2.0 * spread * random_unit,
        ))
    }

    /// True while fewer than `max_attempts` attempts have been made.
    #[must_use]
    pub fn allows_retry(&self, attempts: u32) -> bool {
        attempts < self.fields.max_attempts
    }

    #[must_use]
    pub fn fields(&self) -> RetryPolicyFields {
        self.fields
    }

    fn nominal_delay_s(&self, failures: u32) -> Result<f64, DomainError> {
        let RetryPolicyFields {
            base_delay_s: base,
            multiplier,
            max_delay_s: max,
            ..
        } = self.fields;
        #[expect(clippy::float_cmp, reason = "Python tests `multiplier == 1` exactly")]
        if multiplier == 1.0 {
            return Ok(base);
        }
        // `math.log(x, b)` is `log(x) / log(b)`; `float ** int` is C's `pow`, so `powf`.
        let steps_to_cap = (max / base).ln() / multiplier.ln();
        let steps = f64::from(failures - 1);
        if steps >= steps_to_cap {
            return Ok(max);
        }
        let grown = multiplier.powf(steps);
        // Python's `float ** int` raises `OverflowError` here; only a NaN cap lets it get this far.
        if grown.is_infinite() && multiplier.is_finite() {
            return Err(invariant("retry delay overflows"));
        }
        Ok(base * grown)
    }
}

/// Python's `min(a, b)`: `b` only when `b < a`, so a NaN `b` gives `a`.
fn py_min(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}

fn invariant(message: &str) -> DomainError {
    DomainError::Invariant(message.to_owned())
}

/// Consecutive failures of one key (channel, recorder...) and when it may be tried again.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct BackoffState {
    failures: u32,
    retry_at: Option<Timestamp>,
}

impl BackoffState {
    /// Python refuses a negative count; `u32` cannot hold one.
    #[must_use]
    pub fn new(failures: u32, retry_at: Option<Timestamp>) -> Self {
        Self { failures, retry_at }
    }

    #[must_use]
    pub fn failures(&self) -> u32 {
        self.failures
    }

    #[must_use]
    pub fn retry_at(&self) -> Option<Timestamp> {
        self.retry_at
    }

    #[must_use]
    pub fn ready(&self, now: Timestamp) -> bool {
        self.retry_at.is_none_or(|at| now >= at)
    }

    #[must_use]
    pub fn exhausted(&self, policy: &RetryPolicy) -> bool {
        !policy.allows_retry(self.failures)
    }

    /// One more failure, and the time of the next try.
    ///
    /// # Errors
    /// As [`RetryPolicy::delay_s`]; also for a delay that is not a finite number of seconds or
    /// leaves the calendar, where Python fails with `ValueError` or `OverflowError`.
    pub fn record_failure(
        &self,
        policy: &RetryPolicy,
        now: Timestamp,
        random_unit: f64,
    ) -> Result<Self, DomainError> {
        let failures = self.failures.saturating_add(1);
        let delay_s = policy.delay_s(failures, random_unit)?;
        let at = py_timedelta_seconds(delay_s)
            .and_then(|delay| now.checked_add(delay).ok())
            .ok_or_else(|| {
                DomainError::Invariant(format!("cannot wait {} s", py_float_repr(delay_s)))
            })?;
        Ok(Self::new(failures, Some(at)))
    }
}

/// `timedelta(seconds=x)` as CPython builds it: whole seconds, whole microseconds of the
/// fraction, then the leftover rounded half to even (judged on the microsecond total).
fn py_timedelta_seconds(seconds: f64) -> Option<SignedDuration> {
    if !seconds.is_finite() || seconds.abs() >= 1e12 {
        return None;
    }
    let secs_part = seconds.trunc();
    let micros = (seconds - secs_part) * 1e6;
    let micros_part = micros.trunc();
    let leftover = micros - micros_part;
    #[expect(
        clippy::cast_possible_truncation,
        reason = "below 1e12 s, so the microseconds fit in an i64"
    )]
    let total = secs_part as i64 * 1_000_000 + micros_part as i64;
    let mut rounded = leftover.round();
    #[expect(clippy::float_cmp, reason = "CPython checks for an exact tie")]
    let tie = (rounded - leftover).abs() == 0.5;
    if tie {
        let odd = if total % 2 == 0 { 0.0 } else { 1.0 };
        rounded = 2.0 * f64::midpoint(leftover, odd).round() - odd;
    }
    #[expect(clippy::cast_possible_truncation, reason = "-1, 0 or 1")]
    let rounded = rounded as i64;
    Some(SignedDuration::from_micros(total + rounded))
}

#[cfg(test)]
mod tests;
