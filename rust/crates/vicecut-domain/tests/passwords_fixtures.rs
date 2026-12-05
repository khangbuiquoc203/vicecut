//! scrypt digests and the length policy against what Python answered
//! (`tests/fixtures/passwords.json`): a password saved by the Python app must still sign in.
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use serde::Deserialize;
use vicecut_domain::passwords::{PasswordHash, validate_new_password};

#[derive(Deserialize)]
struct Fixture {
    digests: Vec<DigestCase>,
    lengths: Vec<LengthCase>,
}

#[derive(Deserialize)]
struct DigestCase {
    password: String,
    salt: String,
    digest: String,
}

#[derive(Deserialize)]
struct LengthCase {
    password: String,
    ok: Option<bool>,
    error: Option<String>,
}

fn fixture() -> Fixture {
    serde_json::from_str(include_str!("fixtures/passwords.json")).expect("passwords.json parses")
}

fn from_hex(text: &str) -> Vec<u8> {
    (0..text.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&text[i..i + 2], 16).expect("hex"))
        .collect()
}

#[test]
fn digests_are_pythons_byte_for_byte() {
    for case in fixture().digests {
        let digest = from_hex(&case.digest);
        let created =
            PasswordHash::create(&case.password, from_hex(&case.salt)).expect("a long salt");
        assert_eq!(created.digest(), digest.as_slice(), "{:?}", case.password);
        let stored = PasswordHash::new(from_hex(&case.salt), &digest).expect("well formed");
        assert!(stored.matches(&case.password), "{:?}", case.password);
        assert!(!stored.matches(&format!("{} ", case.password)));
    }
}

#[test]
fn lengths_are_counted_in_code_points_as_python_does() {
    for case in fixture().lengths {
        let answer = validate_new_password(&case.password);
        match (&answer, case.ok, case.error) {
            (Ok(_), Some(true), None) => {}
            (Err(error), None, Some(message)) => assert_eq!(error.to_string(), message),
            _ => panic!("{:?} gave {answer:?}", case.password),
        }
    }
}
