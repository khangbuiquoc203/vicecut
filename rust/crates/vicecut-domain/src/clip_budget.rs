//! How many clips a past video should give (`domain/clip_budget.py`): a set number per hour of
//! video (the owner aims for 5), so a three-hour stream gives three times the clips of a one-hour
//! one.

use crate::errors::DomainError;
use crate::python_text::py_float_repr;

/// An 8-hour stream at 5 an hour; beyond that the scan takes hours.
pub const MAX_CLIPS_PER_VIDEO: u32 = 40;
const HOUR_S: f64 = 3600.0;

/// At least one clip (the length may be unknown: 0), at most [`MAX_CLIPS_PER_VIDEO`]; halves
/// round up, so half an hour at 5 an hour gives 3.
///
/// # Errors
/// `DomainError::Invariant` for a negative length or fewer than one clip an hour. A length that
/// is not a finite number is refused too, where Python fails with a `ValueError` or an
/// `OverflowError` in `math.floor`.
pub fn clips_for(duration_s: f64, per_hour: i64) -> Result<u32, DomainError> {
    if duration_s < 0.0 || !duration_s.is_finite() || per_hour < 1 {
        return Err(DomainError::Invariant(format!(
            "cannot budget {per_hour} clip(s) an hour for {} s",
            py_float_repr(duration_s)
        )));
    }
    #[expect(
        clippy::cast_precision_loss,
        reason = "Python turns the int into a float the same way"
    )]
    let wanted = (duration_s / HOUR_S * per_hour as f64 + 0.5).floor();
    #[expect(
        clippy::cast_possible_truncation,
        clippy::cast_sign_loss,
        reason = "clamped to 1..=40 first"
    )]
    let clips = wanted.clamp(1.0, f64::from(MAX_CLIPS_PER_VIDEO)) as u32;
    Ok(clips)
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/domain/test_clip_budget.py`.
    use super::*;

    #[test]
    fn five_an_hour_rounded_to_the_nearest_clip() {
        for (hours, clips) in [
            (1.0, 5),
            (3.0, 15),
            (0.5, 3),
            (1.3, 7),
            (0.05, 1),
            (2.1, 11),
        ] {
            assert_eq!(clips_for(hours * 3600.0, 5), Ok(clips), "{hours} h");
        }
    }

    #[test]
    fn a_very_long_video_stops_at_the_cap() {
        assert_eq!(clips_for(20.0 * 3600.0, 5), Ok(MAX_CLIPS_PER_VIDEO));
    }

    #[test]
    fn an_unknown_length_still_gives_one_clip() {
        assert_eq!(clips_for(0.0, 5), Ok(1));
    }

    #[test]
    fn the_inputs_make_sense() {
        for (duration, per_hour) in [(-1.0, 5), (3600.0, 0), (f64::NAN, 5), (f64::INFINITY, 5)] {
            assert!(clips_for(duration, per_hour).is_err(), "{duration} s");
        }
    }
}
