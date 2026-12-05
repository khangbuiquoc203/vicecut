//! Every setting check against what Python answered (`tests/fixtures/settings_validation.json`):
//! codes, messages (`{minimum:g}`), Python's `re.fullmatch` on the real setting patterns, and
//! lengths in code points.
#![expect(
    clippy::expect_used,
    reason = "a broken fixture should stop the test loudly"
)]

use serde::Deserialize;
use vicecut_domain::settings_schema::{FieldKind, FieldSpec};
use vicecut_domain::settings_validation::{FieldValue, field_errors};

#[derive(Deserialize)]
struct Fixture {
    specs: Vec<Spec>,
    cases: Vec<Case>,
}

#[derive(Deserialize)]
struct Spec {
    path: String,
    kind: String,
    minimum: Option<f64>,
    maximum: Option<f64>,
    choices: Vec<String>,
    required: bool,
    max_length: u32,
    max_items: u32,
    pattern: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Value {
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(String),
    Tags(Vec<String>),
}

#[derive(Deserialize)]
struct Case {
    spec: usize,
    value: Value,
    errors: Vec<[String; 3]>,
}

fn fixture() -> Fixture {
    serde_json::from_str(include_str!("fixtures/settings_validation.json"))
        .expect("settings_validation.json parses")
}

fn kind(name: &str) -> FieldKind {
    [
        FieldKind::Int,
        FieldKind::Float,
        FieldKind::Bool,
        FieldKind::Str,
        FieldKind::Text,
        FieldKind::Enum,
        FieldKind::Tags,
    ]
    .into_iter()
    .find(|k| k.as_str() == name)
    .expect("a known kind")
}

/// The schema holds `'static` text; the test leaks its few strings to build one.
fn field_spec(spec: Spec) -> FieldSpec {
    let choices: Vec<&'static str> = spec.choices.into_iter().map(|c| &*c.leak()).collect();
    FieldSpec {
        minimum: spec.minimum,
        maximum: spec.maximum,
        choices: choices.leak(),
        required: spec.required,
        max_length: spec.max_length,
        max_items: spec.max_items,
        pattern: spec.pattern.map(|p| &*p.leak()),
        ..FieldSpec::new(spec.path.leak(), kind(&spec.kind))
    }
}

fn field_value(value: &Value) -> FieldValue<'_> {
    match value {
        Value::Bool(b) => FieldValue::Bool(*b),
        Value::Int(i) => FieldValue::Int(*i),
        Value::Float(x) => FieldValue::Float(*x),
        Value::Str(s) => FieldValue::Str(s),
        Value::Tags(items) => FieldValue::Tags(items),
    }
}

#[test]
fn every_check_agrees_with_python() {
    let f = fixture();
    let specs: Vec<FieldSpec> = f.specs.into_iter().map(field_spec).collect();
    for case in f.cases {
        let spec = &specs[case.spec];
        let errors: Vec<[String; 3]> = field_errors(spec, field_value(&case.value))
            .into_iter()
            .map(|e| [e.path, e.code, e.message])
            .collect();
        assert_eq!(errors, case.errors, "{} with {:?}", spec.path, case.value);
    }
}
