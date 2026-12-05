//! Python's number built-ins whose edge cases differ from Rust's (ADR-024): `min` and `max` keep
//! the first argument unless the second is strictly smaller or larger, so a NaN survives or
//! disappears depending on its place, and `round(x)` rounds half to even.

/// Python's `min(a, b)`: `b` only when `b < a`, so a NaN `b` gives `a` and a NaN `a` stays.
#[must_use]
pub fn py_min(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}

/// Python's `max(a, b)`: `b` only when `b > a`.
#[must_use]
pub fn py_max(a: f64, b: f64) -> f64 {
    if b > a { b } else { a }
}

/// Python's `round(x)` with no digits: the nearest integer, halves to the even one. `None` for a
/// NaN or a value outside `i64`, where Python raises `ValueError` or gives a huge `int`.
#[must_use]
pub fn py_round(x: f64) -> Option<i64> {
    let rounded = x.round_ties_even();
    // `i64::MAX as f64` rounds up to 2^63, which no longer fits: compare against 2^63 itself.
    let fits = (-9_223_372_036_854_775_808.0..9_223_372_036_854_775_808.0).contains(&rounded);
    #[expect(clippy::cast_possible_truncation, reason = "checked to fit just above")]
    fits.then_some(rounded as i64)
}

/// Python 3.12's `sum()` of floats: the start is the int 0, then Neumaier's compensated sum,
/// with the compensation left out when it is not finite (so an infinite sum stays infinite).
#[must_use]
pub fn py_sum(values: &[f64]) -> f64 {
    let Some((first, rest)) = values.split_first() else {
        return 0.0;
    };
    let (mut total, mut compensation) = (0.0 + first, 0.0);
    for &x in rest {
        let t = total + x;
        compensation += if total.abs() >= x.abs() {
            (total - t) + x
        } else {
            (x - t) + total
        };
        total = t;
    }
    if compensation != 0.0 && compensation.is_finite() {
        total += compensation;
    }
    total
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn min_and_max_keep_the_first_argument_on_a_tie_or_a_nan() {
        assert!(py_min(f64::NAN, 1.0).is_nan());
        assert_eq!(py_min(1.0, f64::NAN), 1.0);
        assert!(py_max(f64::NAN, 0.0).is_nan());
        assert_eq!(py_max(0.0, f64::NAN), 0.0);
        assert!(py_max(-0.0, 0.0).is_sign_negative(), "0.0 > -0.0 is false");
    }

    #[test]
    fn round_goes_half_to_even() {
        let rounded: Vec<Option<i64>> = [0.5, 1.5, 2.5, -0.5, -1.5, 426.5004, 2.4999]
            .into_iter()
            .map(py_round)
            .collect();
        assert_eq!(
            rounded,
            [
                Some(0),
                Some(2),
                Some(2),
                Some(0),
                Some(-2),
                Some(427),
                Some(2)
            ]
        );
        assert_eq!(py_round(f64::NAN), None);
        assert_eq!(py_round(1e19), None);
    }

    #[test]
    fn sum_compensates_like_python_3_12() {
        assert_eq!(
            py_sum(&[0.1; 10]),
            1.0,
            "a plain loop gives 0.9999999999999999"
        );
        assert_eq!(py_sum(&[1e100, 1.0, -1e100]), 1.0);
        assert_eq!(py_sum(&[]), 0.0);
        assert!(py_sum(&[-0.0]).is_sign_positive(), "the start is the int 0");
        assert_eq!(py_sum(&[f64::INFINITY, 1.0]), f64::INFINITY);
        assert!(py_sum(&[f64::INFINITY, f64::NEG_INFINITY]).is_nan());
    }
}
