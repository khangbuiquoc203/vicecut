//! Translated from `python/tests/unit/test_hook_domain.py` (the parts in `domain/hooks.py`).

use super::*;

fn candidate(text: &str, kind: HookKind, source: Option<&str>, score: f64) -> HookCandidateFields {
    HookCandidateFields {
        source_quote: source.map(str::to_owned),
        humor_score: score,
        ..HookCandidateFields::new(text, kind)
    }
}

fn quote(text: &str, source: &str, score: f64) -> Result<HookCandidate, DomainError> {
    HookCandidate::try_from(candidate(text, HookKind::Quote, Some(source), score))
}

fn creative(text: &str, score: f64) -> Result<HookCandidate, DomainError> {
    HookCandidate::try_from(candidate(text, HookKind::Creative, None, score))
}

#[test]
fn invariants() {
    assert!(creative("   ", 0.0).is_err());
    let error = creative("Hay", 11.0).err();
    assert_eq!(
        error,
        Some(DomainError::Invariant(
            "humor_score out of range: 11.0".into()
        ))
    );
    assert!(creative("Hay", f64::NAN).is_err());
    let unquoted = HookCandidate::try_from(HookCandidateFields::new("\"ủa\"", HookKind::Quote));
    assert!(unquoted.is_err(), "a quote must say what it quotes");
}

#[test]
fn with_score_keeps_the_rest() -> Result<(), DomainError> {
    let scored = quote("\"Ủa xe tôi đâu\"", "ủa xe tôi đâu", 0.0)?.with_score(8.5, "bất ngờ")?;
    assert_eq!(scored.humor_score(), 8.5);
    assert_eq!(scored.reason(), "bất ngờ");
    assert_eq!(scored.source_quote(), Some("ủa xe tôi đâu"));
    assert!(
        scored.with_score(10.5, "").is_err(),
        "the new score is checked too"
    );
    Ok(())
}

#[test]
fn short_text_stays_on_one_line() {
    assert_eq!(wrap_hook("Ủa xe tôi đâu", 28), ["Ủa xe tôi đâu"]);
}

#[test]
fn balanced_two_lines_without_orphan_word() {
    let lines = wrap_hook("Khi xe vừa bay lên trời: \"ủa xe tôi đâu\"", 28);
    assert_eq!(lines, ["Khi xe vừa bay lên trời:", "\"ủa xe tôi đâu\""]);
}

#[test]
fn never_leaves_a_single_word_on_line_two() {
    let text = "Xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee bay";
    assert_eq!(wrap_hook(text, 10), [text]);
}

#[test]
fn display_time_scales_with_length_within_bounds() -> Result<(), DomainError> {
    let timing = HookTiming::default();
    assert_eq!(hook_display_seconds("Ngắn", timing)?, 2.5);
    assert!((hook_display_seconds(&"x".repeat(45), timing)? - 3.0).abs() < 1e-12);
    assert_eq!(hook_display_seconds(&"x".repeat(200), timing)?, 4.0);
    let frozen = HookTiming {
        chars_per_second: 0.0,
        ..timing
    };
    assert!(
        hook_display_seconds("x", frozen).is_err(),
        "Python divides by zero"
    );
    Ok(())
}

#[test]
fn quoted_part_finds_straight_and_curly_quotes() {
    assert_eq!(
        quoted_part("Khi xe bay: \"ủa xe tôi đâu\""),
        "ủa xe tôi đâu"
    );
    assert_eq!(quoted_part("Khi xe bay: “ủa xe tôi đâu”"), "ủa xe tôi đâu");
    assert_eq!(quoted_part("POV: xe bay"), "");
}

struct Pair {
    quote: HookCandidate,
    creative: HookCandidate,
}

fn pair() -> Result<Pair, DomainError> {
    Ok(Pair {
        quote: quote("\"Ủa xe tôi đâu\"", "ủa xe tôi đâu", 7.0)?,
        creative: creative("POV: xe tự bay", 8.0)?,
    })
}

#[test]
fn auto_takes_the_funniest() -> Result<(), DomainError> {
    let Pair { quote, creative } = pair()?;
    let both = [quote, creative.clone()];
    assert_eq!(choose_hook(&both, HookStrategy::Auto)?, &creative);
    Ok(())
}

#[test]
fn quote_first_allows_one_point_gap() -> Result<(), DomainError> {
    let Pair {
        quote: q,
        creative: c,
    } = pair()?;
    assert_eq!(
        choose_hook(&[q.clone(), c.clone()], HookStrategy::QuoteFirst)?,
        &q
    );
    let weak = quote("\"Ủa\"", "ủa", 5.0)?;
    assert_eq!(
        choose_hook(&[weak, c.clone()], HookStrategy::QuoteFirst)?,
        &c
    );
    assert_eq!(
        choose_hook(std::slice::from_ref(&c), HookStrategy::QuoteFirst)?,
        &c
    );
    Ok(())
}

#[test]
fn creative_strategy() -> Result<(), DomainError> {
    let c = pair()?.creative;
    let best_quote = quote("\"Ủa\"", "ủa", 10.0)?;
    let both = [best_quote.clone(), c.clone()];
    assert_eq!(choose_hook(&both, HookStrategy::Creative)?, &c);
    assert_eq!(
        choose_hook(std::slice::from_ref(&best_quote), HookStrategy::Creative)?,
        &best_quote
    );
    Ok(())
}

#[test]
fn the_first_one_wins_a_tie() -> Result<(), DomainError> {
    let first = creative("Một", 6.0)?;
    let second = creative("Hai", 6.0)?;
    let both = [first.clone(), second];
    let chosen = choose_hook(&both, HookStrategy::Auto)?;
    assert_eq!(chosen.text(), first.text());
    Ok(())
}

#[test]
fn empty() {
    let error = choose_hook(&[], HookStrategy::Auto).err();
    assert!(matches!(error, Some(DomainError::NoHookCandidate(_))));
}

#[test]
fn kinds_and_strategies_keep_their_python_names() {
    assert_eq!(HookKind::Quote.as_str(), "quote");
    assert_eq!(HookStrategy::QuoteFirst.as_str(), "quote_first");
}
