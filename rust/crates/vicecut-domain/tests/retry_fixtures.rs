//! Retry delays to the last bit, the policy's error messages and the time of the next try,
//! against what Python answered (`tests/fixtures/retry.json`).
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use std::collections::HashMap;

use jiff::Timestamp;
use serde::Deserialize;
use vicecut_domain::retry::{BackoffState, RetryPolicy, RetryPolicyFields};

#[derive(Deserialize)]
struct Fixture {
    now: String,
    policies: Vec<PolicyCase>,
    bad_policies: Vec<BadPolicy>,
}

#[derive(Deserialize)]
struct PolicyCase {
    policy: HashMap<String, String>,
    delays: Vec<DelayCase>,
    /// `None` where Python's `timedelta` refused the delay (a NaN).
    schedule: Vec<Option<String>>,
}

#[derive(Deserialize)]
struct DelayCase {
    failures: u32,
    unit: String,
    ok: Option<String>,
    error: Option<String>,
    /// Python raised `OverflowError`; Rust refuses with a `DomainError`.
    #[serde(default)]
    overflow: bool,
}

#[derive(Deserialize)]
struct BadPolicy {
    policy: HashMap<String, String>,
    error: Option<String>,
}

fn fixture() -> Fixture {
    serde_json::from_str(include_str!("fixtures/retry.json")).expect("retry.json parses")
}

fn float(bits: &str) -> f64 {
    f64::from_bits(u64::from_str_radix(bits, 16).expect("hex bits"))
}

/// Python's keyword arguments over the defaults.
fn fields(kwargs: &HashMap<String, String>) -> RetryPolicyFields {
    let mut f = RetryPolicyFields::default();
    for (key, bits) in kwargs {
        let value = &float(bits);
        match key.as_str() {
            "base_delay_s" => f.base_delay_s = *value,
            "multiplier" => f.multiplier = *value,
            "max_delay_s" => f.max_delay_s = *value,
            "jitter" => f.jitter = *value,
            // A whole number in the fixture: `0.0` prints as `0`.
            "max_attempts" => f.max_attempts = value.to_string().parse().expect("a count"),
            other => unreachable!("unknown policy field {other}"),
        }
    }
    f
}

#[test]
fn delays_are_pythons_to_the_last_bit() {
    for case in fixture().policies {
        let policy = RetryPolicy::try_from(fields(&case.policy)).expect("a valid policy");
        for d in case.delays {
            let answer = policy.delay_s(d.failures, float(&d.unit));
            let context = format!("{:?} after {} with {}", case.policy, d.failures, d.unit);
            match (answer, d.ok, d.error) {
                (Ok(delay), Some(bits), None) => {
                    assert_eq!(delay.to_bits(), float(&bits).to_bits(), "{context}");
                }
                (Err(error), None, Some(message)) => {
                    assert_eq!(error.to_string(), message, "{context}");
                }
                (Err(_), None, None) if d.overflow => {}
                (answer, ..) => panic!("{context} gave {answer:?}"),
            }
        }
    }
}

#[test]
fn next_tries_land_on_pythons_microsecond() {
    let f = fixture();
    let now: Timestamp = f.now.parse().expect("an RFC 3339 time");
    for case in f.policies {
        let policy = RetryPolicy::try_from(fields(&case.policy)).expect("a valid policy");
        let mut state = BackoffState::default();
        let units = [
            0.5,
            0.0,
            1.0,
            0.333_333_333_333_333_3,
            0.999_999_9,
            0.123_456_7,
        ];
        for (unit, expected) in units.into_iter().zip(&case.schedule) {
            let Some(expected) = expected else {
                assert!(state.record_failure(&policy, now, unit).is_err());
                continue;
            };
            state = state
                .record_failure(&policy, now, unit)
                .expect("valid arguments");
            let expected: Timestamp = expected.parse().expect("an RFC 3339 time");
            assert_eq!(state.retry_at(), Some(expected), "{:?} {unit}", case.policy);
        }
    }
}

#[test]
fn bad_policies_are_refused_with_pythons_message() {
    for case in fixture().bad_policies {
        let answer = RetryPolicy::try_from(fields(&case.policy));
        assert_eq!(
            answer.err().map(|e| e.to_string()),
            case.error,
            "{:?}",
            case.policy
        );
    }
}
