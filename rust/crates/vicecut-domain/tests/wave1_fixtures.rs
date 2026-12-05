//! Wave 1 answers what Python answered on the inputs in `tests/fixtures/wave1.json`, error
//! messages included: the API returns them to the browser (ADR-020).
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use serde::Deserialize;
use serde::de::DeserializeOwned;
use vicecut_domain::accounts::validate_account_name;
use vicecut_domain::clip_appeal::clip_appeal;
use vicecut_domain::clip_budget::clips_for;
use vicecut_domain::errors::DomainError;
use vicecut_domain::scanned_videos::youtube_video_id;

#[derive(Deserialize)]
struct Wave1 {
    account_names: Vec<Case<NameInput, String>>,
    video_ids: Vec<Case<UrlInput, String>>,
    clips_for: Vec<Case<BudgetInput, u32>>,
    clip_appeal: Vec<Case<AppealInput, f64>>,
}

/// One input and Python's answer: `ok` or the message of the `DomainError` it raised.
#[derive(Deserialize)]
#[serde(bound = "I: DeserializeOwned, T: DeserializeOwned")]
struct Case<I, T> {
    #[serde(flatten)]
    input: I,
    ok: Option<T>,
    error: Option<String>,
}

#[derive(Debug, Deserialize)]
struct NameInput {
    name: String,
}

#[derive(Debug, Deserialize)]
struct UrlInput {
    url: String,
}

#[derive(Debug, Deserialize)]
struct BudgetInput {
    duration_s: f64,
    per_hour: i64,
}

#[derive(Debug, Deserialize)]
struct AppealInput {
    score: i64,
    action: Option<i64>,
}

fn wave1() -> Wave1 {
    serde_json::from_str(include_str!("fixtures/wave1.json")).expect("wave1.json parses")
}

/// Rust's answer, as Python's `ok` or `error`.
fn check<I: std::fmt::Debug, T: PartialEq + std::fmt::Debug>(
    case: &Case<I, T>,
    answer: &Result<T, DomainError>,
) {
    let python = (case.ok.as_ref(), case.error.as_deref());
    match answer {
        Ok(value) => assert_eq!(python, (Some(value), None), "{:?}", case.input),
        Err(error) => assert_eq!(
            python,
            (None, Some(error.to_string().as_str())),
            "{:?}",
            case.input
        ),
    }
}

#[test]
fn account_names_agree_with_python() {
    for case in wave1().account_names {
        check(&case, &validate_account_name(&case.input.name));
    }
}

#[test]
fn video_ids_agree_with_python() {
    for case in wave1().video_ids {
        check(&case, &youtube_video_id(&case.input.url));
    }
}

#[test]
fn clip_budgets_agree_with_python() {
    for case in wave1().clips_for {
        check(
            &case,
            &clips_for(case.input.duration_s, case.input.per_hour),
        );
    }
}

#[test]
fn clip_appeal_agrees_with_python_to_the_last_bit() {
    for case in wave1().clip_appeal {
        check(&case, &clip_appeal(case.input.score, case.input.action));
    }
}
