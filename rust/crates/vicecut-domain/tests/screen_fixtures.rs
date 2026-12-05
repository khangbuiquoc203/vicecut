//! Screen areas, webcams, scene reports and signal peaks against what Python answered
//! (`tests/fixtures/screen.json`), error messages included.
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use serde::Deserialize;
use serde_json::Value;
use vicecut_domain::errors::DomainError;
use vicecut_domain::screen::{
    FrameSize, Pixels, SceneReport, SceneReportFields, ScreenArea, Webcam,
};
use vicecut_domain::signals::{SignalPeak, SourceName, SourceSignal, clamp01};

#[derive(Deserialize)]
struct Fixture {
    frames: Vec<[u32; 2]>,
    points: Vec<[f64; 2]>,
    areas: Vec<Case<AreaInput>>,
    of_pixels: Vec<Case<PixelsInput>>,
    webcams: Vec<Case<WebcamInput>>,
    scenes: Vec<Case<SceneInput>>,
    peaks: Vec<Case<PeakInput>>,
    signals: Vec<Case<SignalInput>>,
    clamp01: Vec<ClampCase>,
}

/// One input and Python's answer: `ok` (any JSON) or a `DomainError` message.
#[derive(Deserialize)]
struct Case<I> {
    #[serde(flatten)]
    input: I,
    #[serde(default)]
    ok: Value,
    error: Option<String>,
}

#[derive(Debug, Deserialize)]
struct AreaInput {
    area: [f64; 4],
}

#[derive(Debug, Deserialize)]
struct PixelsInput {
    pixels: [u32; 4],
    frame: [u32; 2],
}

#[derive(Debug, Deserialize)]
struct WebcamInput {
    #[serde(rename = "box")]
    bounds: [f64; 4],
    face: [f64; 4],
}

#[derive(Debug, Deserialize)]
struct SceneInput {
    game: String,
    target: bool,
    confidence: f64,
    action: Option<i64>,
}

#[derive(Debug, Deserialize)]
struct PeakInput {
    center_s: f64,
    strength: f64,
}

#[derive(Debug, Deserialize)]
struct SignalInput {
    confidence: f64,
}

#[derive(Deserialize)]
struct ClampCase {
    value: String,
    ok: String,
}

fn fixture() -> Fixture {
    serde_json::from_str(include_str!("fixtures/screen.json")).expect("screen.json parses")
}

/// Rust's answer as JSON, or its error message, against Python's.
fn check<I: std::fmt::Debug>(case: &Case<I>, answer: Result<Value, DomainError>) {
    let python = case.error.clone().map_or_else(|| Ok(case.ok.clone()), Err);
    assert_eq!(
        answer.map_err(|e| e.to_string()),
        python,
        "{:?}",
        case.input
    );
}

fn area([x, y, w, h]: [f64; 4]) -> Result<ScreenArea, DomainError> {
    ScreenArea::new(x, y, w, h)
}

fn frame([width, height]: [u32; 2]) -> FrameSize {
    FrameSize { width, height }
}

fn area_answer(a: ScreenArea, f: &Fixture) -> Value {
    let pixels: Vec<[u32; 4]> = f
        .frames
        .iter()
        .map(|size| a.pixels(frame(*size)))
        .map(|p| [p.x, p.y, p.w, p.h])
        .collect();
    let holds: Vec<bool> = f.points.iter().map(|[x, y]| a.holds((*x, *y))).collect();
    let (cx, cy) = a.centre();
    serde_json::json!({"centre": [cx, cy], "pixels": pixels, "holds": holds})
}

#[test]
fn areas_agree_with_python() {
    let f = fixture();
    for case in &f.areas {
        check(case, area(case.input.area).map(|a| area_answer(a, &f)));
    }
    for case in &f.of_pixels {
        let [px, py, pw, ph] = case.input.pixels;
        let pixels = Pixels {
            x: px,
            y: py,
            w: pw,
            h: ph,
        };
        let shared = ScreenArea::of_pixels(pixels, frame(case.input.frame));
        check(
            case,
            shared.map(|a| serde_json::json!([a.x(), a.y(), a.w(), a.h()])),
        );
    }
}

#[test]
fn webcams_and_scenes_agree_with_python() {
    let f = fixture();
    for case in &f.webcams {
        let webcam = Webcam::new(
            area(case.input.bounds).expect("a valid box"),
            area(case.input.face).expect("a valid face"),
        );
        check(case, webcam.map(|_| Value::Null));
    }
    for case in &f.scenes {
        let report = SceneReport::try_from(SceneReportFields {
            game: case.input.game.clone(),
            is_target_game: case.input.target,
            confidence: case.input.confidence,
            description: String::new(),
            action: case.input.action,
        });
        check(case, report.map(|r| Value::Bool(r.shows_other_game())));
    }
}

#[test]
fn peaks_and_signals_agree_with_python() {
    let f = fixture();
    for case in &f.peaks {
        let peak = SignalPeak::new(case.input.center_s, case.input.strength, []);
        check(case, peak.map(|_| Value::Null));
    }
    for case in &f.signals {
        let peak = SignalPeak::new(1.0, 0.5, []).expect("a valid peak");
        let signal = SourceSignal::new(
            SourceName::Chat,
            vec![peak],
            case.input.confidence,
            String::new(),
        );
        check(case, signal.map(|s| Value::Bool(s.available())));
    }
    for case in f.clamp01 {
        let bits = |hex: &str| u64::from_str_radix(hex, 16).expect("hex bits");
        let clamped = clamp01(f64::from_bits(bits(&case.value)));
        assert_eq!(clamped.to_bits(), bits(&case.ok), "{}", case.value);
    }
}
