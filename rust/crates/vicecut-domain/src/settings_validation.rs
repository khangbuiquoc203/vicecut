//! Per-field checks driven by `settings_schema` (`domain/settings_validation.py`); every problem
//! is reported, not just the first. `InvalidSettingsError` is `DomainError::InvalidSettings`.

use crate::python_text::{py_format_g, py_fullmatch_regex, py_strip};
use crate::settings_schema::{FieldKind, FieldSpec};

/// `path` is `<section>.<field>` (or `<section>` / `version`) so the UI can place it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SettingError {
    pub path: String,
    pub code: String,
    pub message: String,
}

impl SettingError {
    #[must_use]
    pub fn new(path: &str, code: &str, message: impl Into<String>) -> Self {
        Self {
            path: path.to_owned(),
            code: code.to_owned(),
            message: message.into(),
        }
    }
}

/// `"; "`-joined `path: message`, the text of Python's `InvalidSettingsError`.
#[must_use]
pub fn settings_message(errors: &[SettingError]) -> String {
    errors
        .iter()
        .map(|e| format!("{}: {}", e.path, e.message))
        .collect::<Vec<_>>()
        .join("; ")
}

/// A value already of the right type. Python picks the checks by the value's type, not by the
/// field's kind, and so does `field_errors`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum FieldValue<'a> {
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(&'a str),
    Tags(&'a [String]),
}

/// Range, length, format and choice checks.
#[must_use]
pub fn field_errors(spec: &FieldSpec, value: FieldValue<'_>) -> Vec<SettingError> {
    let problem = match value {
        FieldValue::Bool(_) => None,
        #[expect(
            clippy::cast_precision_loss,
            reason = "setting integers are far below 2^53; Python compares them with the float limit"
        )]
        FieldValue::Int(number) => number_error(spec, number as f64),
        FieldValue::Float(number) => number_error(spec, number),
        FieldValue::Str(text) => text_error(spec, text),
        FieldValue::Tags(items) => tags_error(spec, items),
    };
    problem.into_iter().collect()
}

fn number_error(spec: &FieldSpec, value: f64) -> Option<SettingError> {
    if let Some(minimum) = spec.minimum.filter(|m| value < *m) {
        let message = format!("must be at least {}", py_format_g(minimum));
        return Some(SettingError::new(spec.path, "too_small", message));
    }
    if let Some(maximum) = spec.maximum.filter(|m| value > *m) {
        let message = format!("must be at most {}", py_format_g(maximum));
        return Some(SettingError::new(spec.path, "too_large", message));
    }
    None
}

fn text_error(spec: &FieldSpec, value: &str) -> Option<SettingError> {
    let error = |code, message: String| Some(SettingError::new(spec.path, code, message));
    if spec.kind == FieldKind::Enum && !spec.choices.contains(&value) {
        return error(
            "invalid_choice",
            format!("must be one of {}", spec.choices.join(", ")),
        );
    }
    if spec.required && py_strip(value).is_empty() {
        return error("required", "is required".to_owned());
    }
    if value.chars().count() > to_usize(spec.max_length) {
        let message = format!("must be at most {} characters", spec.max_length);
        return error("too_long", message);
    }
    if spec
        .pattern
        .is_some_and(|pattern| !fully_matches(pattern, value))
    {
        return error("invalid_format", "has an invalid format".to_owned());
    }
    None
}

/// Python's `re.fullmatch(pattern, value)`. A pattern that does not compile matches nothing; the
/// settings fields' tests compile every pattern of the schema.
fn fully_matches(pattern: &str, value: &str) -> bool {
    py_fullmatch_regex(pattern).is_ok_and(|regex| regex.is_match(value))
}

fn tags_error(spec: &FieldSpec, items: &[String]) -> Option<SettingError> {
    let error = |code, message: String| Some(SettingError::new(spec.path, code, message));
    if items.len() > to_usize(spec.max_items) {
        return error("too_many", format!("at most {} items", spec.max_items));
    }
    if items.iter().any(|item| py_strip(item).is_empty()) {
        return error("blank_item", "items must not be blank".to_owned());
    }
    if items
        .iter()
        .any(|item| item.chars().count() > to_usize(spec.max_length))
    {
        let message = format!("each item must be at most {} characters", spec.max_length);
        return error("item_too_long", message);
    }
    None
}

fn to_usize(limit: u32) -> usize {
    usize::try_from(limit).unwrap_or(usize::MAX)
}

#[cfg(test)]
mod tests {
    //! The cases of `python/tests/unit/domain/test_app_settings.py` that reach these checks; the rest
    //! are pinned by `tests/fixtures/settings_validation.json`.
    use super::*;
    use crate::errors::DomainError;

    #[test]
    fn numbers_name_the_limit_they_broke() {
        let spec = FieldSpec {
            minimum: Some(1.0),
            maximum: Some(1e6),
            ..FieldSpec::new("publishing.max_per_day", FieldKind::Int)
        };
        let errors = field_errors(&spec, FieldValue::Int(0));
        assert_eq!(errors[0].message, "must be at least 1");
        let errors = field_errors(&spec, FieldValue::Float(2e6));
        assert_eq!(
            (errors[0].code.as_str(), errors[0].message.as_str()),
            ("too_large", "must be at most 1e+06")
        );
        assert_eq!(field_errors(&spec, FieldValue::Bool(true)), []);
    }

    #[test]
    fn the_error_joins_every_problem() {
        let error = DomainError::InvalidSettings(vec![
            SettingError::new("a.b", "required", "is required"),
            SettingError::new("version", "stale", "is old"),
        ]);
        assert_eq!(error.to_string(), "a.b: is required; version: is old");
    }
}
