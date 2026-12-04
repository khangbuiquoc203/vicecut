//! The Rust domain answers what the Python domain answered on the inputs in `tests/fixtures`,
//! recorded by `rust/tools/record_fixtures.py` (ADR-020).

use serde::Deserialize;
use vicecut_domain::{eta::SpeedEstimate, topics::mentions_gta6};

/// ADR-003: floats agree within 1e-9 of the larger magnitude (absolute below 1).
fn close(a: Option<f64>, b: Option<f64>) -> bool {
    match (a, b) {
        (None, None) => true,
        (Some(x), Some(y)) => (x - y).abs() <= 1e-9 * x.abs().max(y.abs()).max(1.0),
        _ => false,
    }
}

#[derive(Deserialize)]
struct Topics {
    mentions_gta6: Vec<TitleCase>,
}

#[derive(Deserialize)]
struct TitleCase {
    text: String,
    answer: bool,
}

#[test]
fn mentions_gta6_agrees_with_python() {
    let topics: Topics =
        serde_json::from_str(include_str!("fixtures/topics.json")).expect("topics.json parses");
    for case in topics.mentions_gta6 {
        assert_eq!(mentions_gta6(&case.text), case.answer, "{:?}", case.text);
    }
}

#[derive(Deserialize)]
struct Eta {
    speed_runs: Vec<Vec<Step>>,
}

#[derive(Deserialize)]
struct Step {
    t: f64,
    fraction: f64,
    samples: u32,
    speed: Option<f64>,
    reliable: bool,
    seconds_left: Option<f64>,
    seconds_total: Option<f64>,
}

#[test]
fn speed_estimates_agree_with_python() {
    let eta: Eta =
        serde_json::from_str(include_str!("fixtures/eta.json")).expect("eta.json parses");
    for (run, steps) in eta.speed_runs.iter().enumerate() {
        let mut estimate = SpeedEstimate::default();
        for (i, step) in steps.iter().enumerate() {
            estimate = estimate.observe(step.t, step.fraction);
            let at = format!("run {run}, step {i}");
            assert_eq!(estimate.samples(), step.samples, "{at}");
            assert!(
                close(estimate.speed(), step.speed),
                "{at}: speed {:?} vs {:?}",
                estimate.speed(),
                step.speed
            );
            assert_eq!(estimate.reliable(), step.reliable, "{at}");
            assert!(
                close(estimate.seconds_left(step.fraction), step.seconds_left),
                "{at}: left"
            );
            assert!(
                close(estimate.seconds_total(), step.seconds_total),
                "{at}: total"
            );
        }
    }
}
