//! Translated from `python/tests/unit/engine/test_retry.py`. The hypothesis properties become loops
//! over a dense grid of inputs.

use super::*;

fn now() -> Timestamp {
    "2026-11-21T12:00:00Z".parse().expect("a valid time")
}

fn policy(base_delay_s: f64, multiplier: f64, max_delay_s: f64, jitter: f64) -> RetryPolicy {
    RetryPolicy::try_from(RetryPolicyFields {
        base_delay_s,
        multiplier,
        max_delay_s,
        jitter,
        ..RetryPolicyFields::default()
    })
    .expect("a valid policy")
}

fn delay(policy: &RetryPolicy, failures: u32, unit: f64) -> f64 {
    policy.delay_s(failures, unit).expect("valid arguments")
}

#[test]
fn delay_doubles_until_the_cap() {
    let p = policy(1.0, 2.0, 10.0, 0.0);
    let delays: Vec<f64> = (1..7).map(|n| delay(&p, n, 0.5)).collect();
    assert_eq!(delays, [1.0, 2.0, 4.0, 8.0, 10.0, 10.0]);
}

#[test]
fn constant_policy_with_multiplier_one() {
    assert_eq!(delay(&policy(3.0, 1.0, 10.0, 0.0), 50, 0.0), 3.0);
}

#[test]
fn jitter_spreads_around_nominal() {
    let p = policy(10.0, 2.0, 100.0, 0.2);
    for (unit, expected) in [(0.0, 8.0), (0.5, 10.0), (1.0, 12.0)] {
        assert!((delay(&p, 1, unit) - expected).abs() < 1e-9, "{unit}");
    }
}

#[test]
fn jitter_never_exceeds_max_delay() {
    assert_eq!(delay(&policy(10.0, 2.0, 10.0, 0.5), 3, 1.0), 10.0);
}

#[test]
fn huge_failure_count_does_not_overflow() {
    assert_eq!(delay(&policy(1.0, 10.0, 60.0, 0.0), 10_000, 0.3), 60.0);
    assert_eq!(delay(&policy(1.0, 10.0, 60.0, 0.0), u32::MAX, 0.3), 60.0);
}

#[test]
fn allows_retry_until_max_attempts() {
    let p = RetryPolicy::try_from(RetryPolicyFields {
        max_attempts: 3,
        ..RetryPolicyFields::default()
    })
    .expect("a valid policy");
    assert!(p.allows_retry(2));
    assert!(!p.allows_retry(3));
}

#[test]
fn rejects_invalid_configuration() {
    let d = RetryPolicyFields::default();
    for fields in [
        RetryPolicyFields {
            base_delay_s: 0.0,
            ..d
        },
        RetryPolicyFields {
            base_delay_s: 10.0,
            max_delay_s: 5.0,
            ..d
        },
        RetryPolicyFields {
            multiplier: 0.5,
            ..d
        },
        RetryPolicyFields {
            max_attempts: 0,
            ..d
        },
        RetryPolicyFields { jitter: -0.1, ..d },
        RetryPolicyFields { jitter: 1.5, ..d },
    ] {
        assert!(RetryPolicy::try_from(fields).is_err(), "{fields:?}");
    }
}

#[test]
fn rejects_invalid_delay_arguments() {
    for (failures, unit) in [(0, 0.5), (1, -0.1), (1, 1.1), (1, f64::NAN)] {
        assert!(RetryPolicy::default().delay_s(failures, unit).is_err());
    }
}

#[test]
fn delay_always_within_bounds() {
    for jitter in [0.0, 0.1, 0.5, 0.99, 1.0] {
        let p = policy(2.0, 3.0, 600.0, jitter);
        for failures in 1..=500 {
            for unit in [0.0, 0.001, 0.3, 0.5, 0.77, 1.0] {
                let d = delay(&p, failures, unit);
                assert!(
                    (0.0..=600.0).contains(&d),
                    "{failures} {unit} {jitter}: {d}"
                );
            }
        }
    }
}

#[test]
fn nominal_delay_is_non_decreasing() {
    let p = policy(1.0, 1.7, 900.0, 0.0);
    for failures in 1..=200 {
        assert!(delay(&p, failures + 1, 0.5) >= delay(&p, failures, 0.5));
    }
}

#[test]
fn fresh_state_is_ready_and_not_exhausted() {
    let state = BackoffState::default();
    let p = RetryPolicy::try_from(RetryPolicyFields {
        max_attempts: 1,
        ..RetryPolicyFields::default()
    })
    .expect("a valid policy");
    assert!(state.ready(now()));
    assert!(!state.exhausted(&p));
}

#[test]
fn failure_schedules_next_attempt() {
    let p = policy(5.0, 2.0, 60.0, 0.0);
    let state = BackoffState::default()
        .record_failure(&p, now(), 0.5)
        .and_then(|s| s.record_failure(&p, now(), 0.5))
        .expect("valid arguments");
    assert_eq!(state.failures(), 2);
    assert_eq!(
        state.retry_at(),
        Some(now() + SignedDuration::from_secs(10))
    );
    assert!(!state.ready(now() + SignedDuration::from_secs(9)));
    assert!(state.ready(now() + SignedDuration::from_secs(10)));
}

#[test]
fn exhausted_after_max_attempts() {
    let p = RetryPolicy::try_from(RetryPolicyFields {
        max_attempts: 2,
        jitter: 0.0,
        ..RetryPolicyFields::default()
    })
    .expect("a valid policy");
    let state = BackoffState::default()
        .record_failure(&p, now(), 0.0)
        .and_then(|s| s.record_failure(&p, now(), 0.0))
        .expect("valid arguments");
    assert!(state.exhausted(&p));
}

#[test]
fn seconds_round_to_the_microsecond_half_to_even() {
    let micros = |s: f64| py_timedelta_seconds(s).map(|d| d.as_micros());
    // Values from Python's `timedelta(seconds=...)`.
    for (seconds, expected) in [
        (1.000_000_5, 1_000_001),
        (1.000_001_5, 1_000_001),
        (0.000_002_5, 2),
        (0.000_000_5, 0),
        (7.000_004_5, 7_000_005),
        (-1.5, -1_500_000),
    ] {
        assert_eq!(micros(seconds), Some(expected), "{seconds}");
    }
    assert_eq!(micros(f64::NAN), None);
}
