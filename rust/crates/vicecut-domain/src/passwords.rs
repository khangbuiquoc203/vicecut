//! The Studio password (`domain/passwords.py`): scrypt hashes (pure computation) and the password
//! policy. The digests are Python's `hashlib.scrypt` byte for byte, so a password saved by the
//! Python app still signs in (`tests/fixtures/passwords.json`).
//!
//! The salt is passed in, never generated here: the domain draws no randomness.

use std::fmt;

use subtle::ConstantTimeEq;

use crate::errors::DomainError;

pub const MIN_PASSWORD_LENGTH: usize = 8;
pub const MAX_PASSWORD_LENGTH: usize = 200;
pub const SALT_BYTES: usize = 16;
/// N = 2^14, r = 8, p = 1: about 16 MiB of memory and 50 ms, fine for a login form.
const LOG_N: u8 = 14;
const R: u32 = 8;
const P: u32 = 1;
const DIGEST_BYTES: usize = 32;

/// A salt of at least [`SALT_BYTES`] and the 32-byte scrypt digest of the password.
#[derive(Clone, PartialEq, Eq)]
pub struct PasswordHash {
    salt: Vec<u8>,
    digest: [u8; DIGEST_BYTES],
}

impl PasswordHash {
    /// A stored hash, as read back from the credential file.
    ///
    /// # Errors
    /// `DomainError::Invariant("malformed password hash")` for a short salt or a digest that is
    /// not 32 bytes.
    pub fn new(salt: Vec<u8>, digest: &[u8]) -> Result<Self, DomainError> {
        match <[u8; DIGEST_BYTES]>::try_from(digest) {
            Ok(digest) if salt.len() >= SALT_BYTES => Ok(Self { salt, digest }),
            _ => Err(malformed()),
        }
    }

    /// Hashes a new password with the given salt.
    ///
    /// # Errors
    /// As [`PasswordHash::new`], for a short salt.
    pub fn create(password: &str, salt: Vec<u8>) -> Result<Self, DomainError> {
        let digest = derive(password, &salt).ok_or_else(malformed)?;
        Self::new(salt, &digest)
    }

    /// Compares in constant time, like Python's `hmac.compare_digest`.
    #[must_use]
    pub fn matches(&self, password: &str) -> bool {
        derive(password, &self.salt).is_some_and(|digest| bool::from(digest.ct_eq(&self.digest)))
    }

    #[must_use]
    pub fn salt(&self) -> &[u8] {
        &self.salt
    }

    #[must_use]
    pub fn digest(&self) -> &[u8] {
        &self.digest
    }
}

/// Never prints the salt or the digest: logs must not help an offline guess.
impl fmt::Debug for PasswordHash {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("PasswordHash(..)")
    }
}

/// The new password, if its length in characters (code points, as Python counts) is allowed.
///
/// # Errors
/// `DomainError::Invariant` for fewer than 8 or more than 200 characters.
pub fn validate_new_password(password: &str) -> Result<&str, DomainError> {
    if (MIN_PASSWORD_LENGTH..=MAX_PASSWORD_LENGTH).contains(&password.chars().count()) {
        Ok(password)
    } else {
        Err(DomainError::Invariant(format!(
            "password must be {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters long"
        )))
    }
}

/// `hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)`. `None` only if
/// the constant parameters were refused, which the tests rule out.
fn derive(password: &str, salt: &[u8]) -> Option<[u8; DIGEST_BYTES]> {
    let params = scrypt::Params::new(LOG_N, R, P).ok()?;
    let mut digest = [0; DIGEST_BYTES];
    scrypt::scrypt(password.as_bytes(), salt, &params, &mut digest).ok()?;
    Some(digest)
}

fn malformed() -> DomainError {
    DomainError::Invariant("malformed password hash".to_owned())
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/studio/test_auth.py::TestPasswordHash`.
    use super::*;

    const PASSWORD: &str = "correct horse battery";

    fn salt() -> Vec<u8> {
        (0..16).collect()
    }

    #[test]
    fn matches_only_the_original_password() {
        let hashed = PasswordHash::create(PASSWORD, salt()).expect("a long salt");
        assert!(hashed.matches(PASSWORD));
        assert!(!hashed.matches(&format!("{PASSWORD}x")));
        assert!(!hashed.digest().windows(5).any(|w| w == b"horse"));
    }

    #[test]
    fn a_different_salt_gives_a_different_digest() {
        let reversed: Vec<u8> = salt().into_iter().rev().collect();
        let other = PasswordHash::create(PASSWORD, reversed).expect("a long salt");
        let first = PasswordHash::create(PASSWORD, salt()).expect("a long salt");
        assert_ne!(other.digest(), first.digest());
    }

    #[test]
    fn rejects_malformed_hashes() {
        assert_eq!(
            PasswordHash::new(b"short".to_vec(), &[b'x'; 32]),
            Err(malformed())
        );
        assert_eq!(PasswordHash::new(salt(), b"short"), Err(malformed()));
        assert_eq!(
            PasswordHash::create(PASSWORD, b"short".to_vec()),
            Err(malformed())
        );
    }

    #[test]
    fn policy_rejects_bad_lengths_and_accepts_the_limits() {
        for password in [String::new(), "x".repeat(7), "x".repeat(201)] {
            let error = validate_new_password(&password).expect_err("a bad length");
            assert!(error.to_string().contains("characters long"));
        }
        for length in [MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH] {
            assert!(validate_new_password(&"x".repeat(length)).is_ok());
        }
    }

    #[test]
    fn debug_output_hides_the_hash() {
        let hashed = PasswordHash::create(PASSWORD, salt()).expect("a long salt");
        assert_eq!(format!("{hashed:?}"), "PasswordHash(..)");
    }
}
