//! Hooks against what Python answered (`tests/fixtures/hooks.json`): which candidates pass,
//! wrapping, display time to the bit, quotes and each strategy's pick, error messages included.
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use serde::Deserialize;
use serde_json::Value;
use vicecut_domain::errors::DomainError;
use vicecut_domain::hooks::{
    HookCandidate, HookCandidateFields, HookKind, HookStrategy, HookTiming, choose_hook,
    hook_display_seconds, quoted_part, wrap_hook,
};

#[derive(Deserialize)]
struct Fixture {
    candidates: Vec<Case<CandidateInput>>,
    wraps: Vec<WrapCase>,
    display: Vec<Case<DisplayInput>>,
    quoted: Vec<QuotedCase>,
    choices: Vec<ChoiceCase>,
}

/// One input and Python's answer: `ok`, a `DomainError` message, or a division by zero.
#[derive(Deserialize)]
struct Case<I> {
    #[serde(flatten)]
    input: I,
    #[serde(default)]
    ok: Value,
    error: Option<String>,
    #[serde(default)]
    zero_division: bool,
}

#[derive(Debug, Deserialize)]
struct CandidateInput {
    text: String,
    kind: String,
    source: Option<String>,
    score: String,
}

#[derive(Deserialize)]
struct WrapCase {
    text: String,
    width: usize,
    lines: Vec<String>,
}

#[derive(Debug, Deserialize)]
struct DisplayInput {
    text: String,
    timing: [String; 3],
}

#[derive(Deserialize)]
struct QuotedCase {
    text: String,
    part: String,
}

#[derive(Deserialize)]
struct ChoiceCase {
    candidates: Vec<(String, f64)>,
    picks: serde_json::Map<String, Value>,
}

fn fixture() -> Fixture {
    let text = include_str!("fixtures/hooks.json");
    serde_json::from_str(text).expect("the fixture parses")
}

fn float(bits: &str) -> f64 {
    f64::from_bits(u64::from_str_radix(bits, 16).expect("hex bits"))
}

fn kind(name: &str) -> HookKind {
    if name == "quote" {
        HookKind::Quote
    } else {
        HookKind::Creative
    }
}

/// Python's answer and Rust's must agree: the same value, or the same message.
fn assert_same<I: std::fmt::Debug>(case: &Case<I>, rust: Result<Value, DomainError>) {
    let python = case.error.clone().map_or_else(|| Ok(case.ok.clone()), Err);
    assert_eq!(rust.map_err(|e| e.to_string()), python, "{:?}", case.input);
}

#[test]
fn candidates_pass_and_fail_as_in_python() {
    for case in fixture().candidates {
        let input = &case.input;
        let fields = HookCandidateFields {
            source_quote: input.source.clone(),
            humor_score: float(&input.score),
            ..HookCandidateFields::new(&input.text, kind(&input.kind))
        };
        assert_same(
            &case,
            HookCandidate::try_from(fields).map(|_| Value::Bool(true)),
        );
    }
}

#[test]
fn hooks_wrap_as_in_python() {
    for case in fixture().wraps {
        assert_eq!(
            wrap_hook(&case.text, case.width),
            case.lines,
            "{:?} at {}",
            case.text,
            case.width
        );
    }
}

#[test]
fn display_time_matches_python_to_the_bit() {
    for case in fixture().display {
        let [minimum, chars_per_second, maximum] = case.input.timing.each_ref().map(|b| float(b));
        let timing = HookTiming {
            minimum,
            chars_per_second,
            maximum,
        };
        let rust = hook_display_seconds(&case.input.text, timing);
        if case.zero_division {
            assert!(rust.is_err(), "{:?}: Python divides by zero", case.input);
            continue;
        }
        let bits = rust.map(|s| Value::String(format!("{:016x}", s.to_bits())));
        assert_same(&case, bits);
    }
}

#[test]
fn quotes_are_found_as_in_python() {
    for case in fixture().quoted {
        assert_eq!(quoted_part(&case.text), case.part, "{:?}", case.text);
    }
}

fn pool(candidates: &[(String, f64)]) -> Vec<HookCandidate> {
    let build = |(i, (name, score)): (usize, &(String, f64))| {
        let fields = HookCandidateFields {
            source_quote: Some("q".into()),
            humor_score: *score,
            ..HookCandidateFields::new(&format!("h{i}"), kind(name))
        };
        HookCandidate::try_from(fields).expect("a valid candidate")
    };
    candidates.iter().enumerate().map(build).collect()
}

#[test]
fn every_strategy_picks_what_python_picks() {
    let strategies = [
        ("auto", HookStrategy::Auto),
        ("quote_first", HookStrategy::QuoteFirst),
        ("creative", HookStrategy::Creative),
    ];
    for case in fixture().choices {
        let pool = pool(&case.candidates);
        for (name, strategy) in strategies {
            let python = &case.picks[name];
            let rust =
                choose_hook(&pool, strategy).map(|c| pool.iter().position(|p| std::ptr::eq(p, c)));
            let answer = rust
                .map(|index| index.map(Value::from))
                .map_err(|e| Value::from(e.to_string()));
            let expected = python
                .get("ok")
                .cloned()
                .ok_or_else(|| python["error"].clone());
            assert_eq!(answer.map(|a| a.unwrap_or(Value::Null)), expected, "{name}");
        }
    }
}
