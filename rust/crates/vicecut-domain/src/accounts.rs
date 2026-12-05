//! TikTok accounts Studio posts to (`domain/accounts.py`). Credentials never live here (browser
//! profile and token files).

use jiff::Timestamp;

use crate::errors::DomainError;
use crate::python_text::py_strip;

pub const MAX_NAME_LENGTH: usize = 40;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum AccountMethod {
    /// A logged-in Chromium profile.
    Browser,
    /// TikTok Content Posting API (OAuth token).
    Official,
}

impl AccountMethod {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Browser => "browser",
            Self::Official => "official",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum AccountStatus {
    Connected,
    NeedsLogin,
}

impl AccountStatus {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Connected => "connected",
            Self::NeedsLogin => "needs_login",
        }
    }
}

/// The name doubles as a folder and file name, so it is restricted to a safe alphabet. Returns
/// the name without the spaces around it.
///
/// # Errors
/// `DomainError::Invariant` for an empty, too long or unsafe name.
pub fn validate_account_name(name: &str) -> Result<String, DomainError> {
    let cleaned = py_strip(name);
    if cleaned.chars().count() > MAX_NAME_LENGTH || !is_safe_name(cleaned) {
        return Err(DomainError::Invariant(format!(
            "account name must be 1-{MAX_NAME_LENGTH} letters, digits, '.', '_' or '-' \
             and start with a letter or digit"
        )));
    }
    Ok(cleaned.to_owned())
}

/// Python's `[A-Za-z0-9][A-Za-z0-9_.\-]*`, matched in full.
fn is_safe_name(name: &str) -> bool {
    let mut chars = name.chars();
    chars.next().is_some_and(|c| c.is_ascii_alphanumeric())
        && chars.all(|c| c.is_ascii_alphanumeric() || matches!(c, '_' | '.' | '-'))
}

/// What an [`Account`] is made from; `Account::try_from` checks it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AccountFields {
    pub id: String,
    pub name: String,
    pub method: AccountMethod,
    pub status: AccountStatus,
    pub created_at: Timestamp,
}

/// A TikTok account. `created_at` is a `Timestamp`, an instant, so the Python check that it
/// carries a timezone holds by construction.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Account {
    fields: AccountFields,
}

impl TryFrom<AccountFields> for Account {
    type Error = DomainError;

    /// The name is checked but kept as given, as the Python dataclass does.
    fn try_from(fields: AccountFields) -> Result<Self, DomainError> {
        validate_account_name(&fields.name)?;
        Ok(Self { fields })
    }
}

impl Account {
    #[must_use]
    pub fn id(&self) -> &str {
        &self.fields.id
    }

    #[must_use]
    pub fn name(&self) -> &str {
        &self.fields.name
    }

    #[must_use]
    pub fn method(&self) -> AccountMethod {
        self.fields.method
    }

    #[must_use]
    pub fn status(&self) -> AccountStatus {
        self.fields.status
    }

    #[must_use]
    pub fn created_at(&self) -> Timestamp {
        self.fields.created_at
    }

    #[must_use]
    pub fn with_status(&self, status: AccountStatus) -> Self {
        let mut fields = self.fields.clone();
        fields.status = status;
        Self { fields }
    }
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/studio/test_accounts.py` (the domain part).
    use super::*;

    fn fields(name: &str) -> AccountFields {
        AccountFields {
            id: "1".into(),
            name: name.into(),
            method: AccountMethod::Browser,
            status: AccountStatus::Connected,
            created_at: Timestamp::UNIX_EPOCH,
        }
    }

    #[test]
    fn a_safe_name_comes_back_without_spaces() {
        for name in ["main", "alt_2", "a.b-c", "X9"] {
            assert_eq!(
                validate_account_name(&format!("  {name} ")),
                Ok(name.to_owned())
            );
        }
    }

    #[test]
    fn an_unsafe_name_is_refused() {
        let long = "x".repeat(41);
        for name in [
            "", "  ", "../x", "a/b", "-x", "a b", &long, "a\\b", "Nh\u{e0}",
        ] {
            let error = validate_account_name(name).expect_err(name);
            assert!(error.to_string().contains("account name"), "{name}");
        }
    }

    #[test]
    fn an_account_needs_a_safe_name_and_keeps_it_as_given() {
        let account = Account::try_from(fields(" main ")).expect("a safe name");
        assert_eq!(account.name(), " main ");
        assert!(Account::try_from(fields("a/b")).is_err());
    }

    #[test]
    fn with_status_changes_only_the_status() {
        let account = Account::try_from(fields("main")).expect("a safe name");
        let moved = account.with_status(AccountStatus::NeedsLogin);
        assert_eq!(moved.status(), AccountStatus::NeedsLogin);
        assert_eq!((moved.id(), moved.name()), (account.id(), account.name()));
        assert_eq!(moved.method().as_str(), "browser");
        assert_eq!(moved.status().as_str(), "needs_login");
    }
}
