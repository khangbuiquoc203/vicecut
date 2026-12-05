//! How much a clip should catch someone scrolling fast (`domain/clip_appeal.py`): the AI judge's
//! rating (it reads the speech and the chat, it cannot see) and, when the picture was looked at,
//! how much happens on screen.
//!
//! A GTA clip lives on its picture (crashes, chases, explosions, a body flying), so the picture
//! weighs in; the judge still weighs more, since a loud reaction is what makes people stop.

use crate::errors::DomainError;

/// Share of the appeal that comes from the picture.
pub const ACTION_WEIGHT: f64 = 0.4;
const TOP_OF_SCALE: u8 = 10;

/// `action`: 0 (nothing moves) to 10 (wild chaos); `None` when the picture was not seen.
///
/// # Errors
/// `DomainError::Invariant` when either number is off the 0-10 scale.
pub fn clip_appeal(viral_score: i64, action: Option<i64>) -> Result<f64, DomainError> {
    match (on_scale(viral_score), action.map(on_scale)) {
        (Some(score), None) => Ok(f64::from(score)),
        (Some(score), Some(Some(seen))) => {
            Ok((1.0 - ACTION_WEIGHT) * f64::from(score) + ACTION_WEIGHT * f64::from(seen))
        }
        _ => Err(DomainError::Invariant(format!(
            "score {viral_score} or action {} is off the 0-10 scale",
            action.map_or_else(|| "None".to_owned(), |a| a.to_string())
        ))),
    }
}

fn on_scale(value: i64) -> Option<u8> {
    u8::try_from(value).ok().filter(|v| *v <= TOP_OF_SCALE)
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/domain/test_clip_appeal.py`.
    use super::*;

    #[test]
    fn without_a_look_at_the_picture_the_rating_alone_counts() {
        assert_eq!(clip_appeal(7, None), Ok(7.0));
    }

    #[test]
    fn a_wild_picture_lifts_a_clip_over_a_calm_one_rated_a_bit_higher() {
        let wild = clip_appeal(6, Some(10)).expect("on the scale");
        let calm = clip_appeal(7, Some(2)).expect("on the scale");
        assert!(wild > calm);
        assert_eq!(clip_appeal(8, Some(8)), Ok(8.0));
        assert_eq!(clip_appeal(0, Some(10)), Ok(10.0 * ACTION_WEIGHT));
    }

    #[test]
    fn both_are_on_a_ten_point_scale() {
        for (score, action) in [(11, 5), (5, -1), (5, 11)] {
            assert!(clip_appeal(score, Some(action)).is_err());
        }
    }
}
