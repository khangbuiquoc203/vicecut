//! Job progress against what Python answered (`tests/fixtures/progress.json`): seeded random runs
//! of stage changes, the state after every step (overall progress to the bit), every refusal's
//! message, the stage checks, and Python 3.12's compensated `sum`.
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use jiff::Timestamp;
use serde::Deserialize;
use serde_json::{Value, json};
use vicecut_domain::errors::DomainError;
use vicecut_domain::progress::{
    JobProgress, StagePlan, StageProgress, StageProgressFields, StageStatus,
};
use vicecut_domain::python_math::py_sum;

#[derive(Deserialize)]
struct Fixture {
    plans: Vec<Case<PlanInput>>,
    stages: Vec<Case<StageInput>>,
    runs: Vec<Run>,
    sums: Vec<SumCase>,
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
struct PlanInput {
    key: String,
    weight: String,
}

#[derive(Debug, Deserialize)]
struct StageInput {
    weight: String,
    fraction: String,
    done: i64,
    total: Option<i64>,
}

#[derive(Deserialize)]
struct Run {
    plan: Vec<(String, String)>,
    steps: Vec<Step>,
}

#[derive(Deserialize)]
struct Step {
    op: Vec<Value>,
    error: Option<String>,
    #[serde(flatten)]
    snapshot: serde_json::Map<String, Value>,
}

#[derive(Deserialize)]
struct SumCase {
    values: Vec<String>,
    sum: String,
}

fn fixture() -> Fixture {
    let text = include_str!("fixtures/progress.json");
    serde_json::from_str(text).expect("the fixture parses")
}

fn float(bits: &str) -> f64 {
    f64::from_bits(u64::from_str_radix(bits, 16).expect("hex bits"))
}

fn bits(x: f64) -> Value {
    Value::String(format!("{:016x}", x.to_bits()))
}

fn t0() -> Timestamp {
    "2026-11-22T12:00:00Z".parse().expect("a valid time")
}

/// Python's answer and Rust's must agree: the same value, or the same message.
fn assert_same<I: std::fmt::Debug>(case: &Case<I>, rust: Result<Value, DomainError>) {
    let python = case.error.clone().map_or_else(|| Ok(case.ok.clone()), Err);
    assert_eq!(rust.map_err(|e| e.to_string()), python, "{:?}", case.input);
}

#[test]
fn plans_and_stages_are_checked_as_in_python() {
    let fixture = fixture();
    for case in &fixture.plans {
        let plan = StagePlan::new(&case.input.key, float(&case.input.weight));
        assert_same(case, plan.map(|_| Value::Bool(true)));
    }
    for case in &fixture.stages {
        let input = &case.input;
        let fields = StageProgressFields {
            fraction: float(&input.fraction),
            items_done: input.done,
            items_total: input.total,
            ..StageProgressFields::new("s", float(&input.weight))
        };
        assert_same(
            case,
            StageProgress::try_from(fields).map(|_| Value::Bool(true)),
        );
    }
}

fn text(op: &[Value], at: usize) -> &str {
    op.get(at).and_then(Value::as_str).unwrap_or_default()
}

fn stage_step(progress: &JobProgress, op: &[Value]) -> Result<JobProgress, DomainError> {
    let stage = progress.stage(text(op, 1))?;
    let changed = match text(op, 0) {
        "advance" => {
            let fraction = op[2].as_str().map(float);
            stage.advanced(fraction, op[3].as_str(), None)
        }
        "items" => stage.with_items(op[2].as_i64().expect("a count"), op[3].as_i64())?,
        "finish" => stage.finished(),
        _ => stage.skipped()?,
    };
    Ok(progress.with_stage(changed, t0()))
}

fn step(progress: &JobProgress, op: &[Value]) -> Result<JobProgress, DomainError> {
    match text(op, 0) {
        "enter" => progress.entering(text(op, 1), text(op, 2), t0()),
        "complete" => Ok(progress.completed(t0())),
        "fail" => Ok(progress.failing(text(op, 2), t0())),
        _ => stage_step(progress, op),
    }
}

fn status(stage: &StageProgress) -> &'static str {
    let status: StageStatus = stage.status();
    status.as_str()
}

fn snapshot(progress: &JobProgress) -> serde_json::Map<String, Value> {
    let stages: Vec<Value> = progress
        .stages()
        .iter()
        .map(|s| {
            let f = s.fields();
            json!([
                status(s),
                bits(f.fraction),
                f.items_done,
                f.items_total,
                f.detail,
                f.error
            ])
        })
        .collect();
    let mut map = serde_json::Map::new();
    map.insert("overall".into(), bits(progress.overall()));
    map.insert("current".into(), json!(progress.current_stage()));
    map.insert("eta".into(), progress.eta_s().map_or(Value::Null, bits));
    map.insert("stages".into(), Value::Array(stages));
    map
}

fn planned(plan: &[(String, String)]) -> JobProgress {
    let plans: Vec<StagePlan> = plan
        .iter()
        .map(|(key, weight)| StagePlan::new(key, float(weight)).expect("a valid plan"))
        .collect();
    JobProgress::planned(&plans, t0()).expect("distinct keys")
}

#[test]
fn every_step_of_every_run_matches_python() {
    let mut checked = 0;
    for run in fixture().runs {
        let mut progress = planned(&run.plan);
        for python in run.steps {
            let rust = step(&progress, &python.op);
            let answer = rust.as_ref().map(snapshot).map_err(ToString::to_string);
            let expected = python.error.map_or_else(|| Ok(python.snapshot), Err);
            assert_eq!(answer, expected, "{:?}", python.op);
            if let Ok(next) = rust {
                progress = next;
            }
            checked += 1;
        }
    }
    assert!(checked > 1000, "only {checked} steps recorded");
}

/// The same float, or both NaN: the sign of a NaN made by `inf - inf` is the hardware's (x86
/// sets it, ARM does not), and Python never shows it (`repr` prints `nan`).
fn same_float(rust: f64, python: f64) -> bool {
    rust.to_bits() == python.to_bits() || (rust.is_nan() && python.is_nan())
}

#[test]
fn sums_match_python_3_12_to_the_bit() {
    for case in fixture().sums {
        let values: Vec<f64> = case.values.iter().map(|b| float(b)).collect();
        let (rust, python) = (py_sum(&values), float(&case.sum));
        assert!(
            same_float(rust, python),
            "{:?}: Rust {rust:e}, Python {python:e}",
            case.values
        );
    }
}
