//! The checked models against what Python answered (the model part of `tests/fixtures/hooks.json`):
//! time windows with their messages, which windows overlap, transcript text and verdicts.
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use serde::Deserialize;
use serde_json::Value;
use vicecut_domain::errors::DomainError;
use vicecut_domain::models::{TimeWindow, Transcript, Verdict, VerdictFields, Word};

#[derive(Deserialize)]
struct Fixture {
    windows: Vec<Case<WindowInput>>,
    overlaps: Vec<Vec<bool>>,
    transcripts: Vec<TranscriptCase>,
    verdicts: Vec<Case<VerdictInput>>,
}

#[derive(Deserialize)]
struct Case<I> {
    #[serde(flatten)]
    input: I,
    #[serde(default)]
    ok: Value,
    error: Option<String>,
}

#[derive(Debug, Deserialize)]
struct WindowInput {
    start: String,
    end: String,
}

#[derive(Deserialize)]
struct TranscriptCase {
    words: Vec<String>,
    text: String,
}

#[derive(Debug, Deserialize)]
struct VerdictInput {
    score: i64,
}

fn fixture() -> Fixture {
    let text = include_str!("fixtures/hooks.json");
    serde_json::from_str(text).expect("the fixture parses")
}

fn float(bits: &str) -> f64 {
    f64::from_bits(u64::from_str_radix(bits, 16).expect("hex bits"))
}

/// Python's answer and Rust's must agree: the same value, or the same message.
fn assert_same<I: std::fmt::Debug>(case: &Case<I>, rust: Result<Value, DomainError>) {
    let python = case.error.clone().map_or_else(|| Ok(case.ok.clone()), Err);
    assert_eq!(rust.map_err(|e| e.to_string()), python, "{:?}", case.input);
}

#[test]
fn time_windows_match_python() {
    let fixture = fixture();
    let mut valid = Vec::new();
    for case in &fixture.windows {
        let window = TimeWindow::new(float(&case.input.start), float(&case.input.end));
        if let Ok(found) = window {
            valid.push(found);
        }
        assert_same(
            case,
            window.map(|w| Value::String(format!("{:016x}", w.duration().to_bits()))),
        );
    }
    let overlaps: Vec<Vec<bool>> = valid
        .iter()
        .map(|a| valid.iter().map(|b| a.overlaps(b)).collect())
        .collect();
    assert_eq!(overlaps, fixture.overlaps);
}

#[test]
fn transcript_text_matches_python() {
    for case in fixture().transcripts {
        let words = case.words.iter().map(|text| Word {
            text: text.clone(),
            start: 0.0,
            end: 0.1,
        });
        let transcript = Transcript {
            words: words.collect(),
            language: "vi".into(),
            lines: Vec::new(),
            alternatives: Vec::new(),
        };
        assert_eq!(transcript.text(), case.text, "{:?}", case.words);
    }
}

#[test]
fn verdicts_match_python() {
    for case in fixture().verdicts {
        let fields = VerdictFields {
            viral_score: case.input.score,
            hook: String::new(),
            caption: String::new(),
            hashtags: Vec::new(),
            category: String::new(),
            reason: String::new(),
        };
        assert_same(
            &case,
            Verdict::try_from(fields).map(|v| Value::Bool(v.is_publishable(7))),
        );
    }
}
