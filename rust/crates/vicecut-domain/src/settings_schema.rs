//! Metadata for every user setting: limits, units, choices and when a change takes effect
//! (`domain/settings_schema.py`).
//!
//! This table is the single source for validation, the API's `/settings/schema` and the web form;
//! the UI never re-declares limits or apply levels.

/// Ordered: the highest level among the changes decides what the user must do.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum ApplyLevel {
    /// The next clip / tick / candidate uses the new value.
    Immediate = 1,
    /// Only live sessions started after saving.
    NewSessions = 2,
    /// Needs an engine restart.
    EngineRestart = 3,
}

impl ApplyLevel {
    /// The name the API shows, Python's `name.lower()`.
    #[must_use]
    pub fn label(self) -> &'static str {
        match self {
            Self::Immediate => "immediate",
            Self::NewSessions => "new_sessions",
            Self::EngineRestart => "engine_restart",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum FieldKind {
    Int,
    Float,
    Bool,
    Str,
    /// Multi-line string.
    Text,
    Enum,
    /// List of short strings.
    Tags,
}

impl FieldKind {
    /// The value the API and the database use.
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Int => "int",
            Self::Float => "float",
            Self::Bool => "bool",
            Self::Str => "str",
            Self::Text => "text",
            Self::Enum => "enum",
            Self::Tags => "tags",
        }
    }
}

/// One setting. Written as `FieldSpec { minimum: Some(1.0), ..FieldSpec::new(path, kind) }`, like
/// the Python keyword arguments, so the table of fields stays a constant. Fields are public for
/// that reason: a `FieldSpec` is plain data with no invariant to guard.
#[derive(Clone, Copy, Debug, PartialEq)]
#[expect(
    clippy::struct_excessive_bools,
    reason = "four independent flags of the settings schema, each shown by /settings/schema"
)]
pub struct FieldSpec {
    pub path: &'static str,
    pub kind: FieldKind,
    pub apply: ApplyLevel,
    pub minimum: Option<f64>,
    pub maximum: Option<f64>,
    pub step: Option<f64>,
    pub unit: Option<&'static str>,
    pub choices: &'static [&'static str],
    pub advanced: bool,
    /// Audience content: keep it Vietnamese.
    pub content_vi: bool,
    /// Strings: must not be blank.
    pub required: bool,
    /// Strings: characters; tags: characters per tag.
    pub max_length: u32,
    pub max_items: u32,
    pub pattern: Option<&'static str>,
    pub slider: bool,
}

impl FieldSpec {
    /// A field with Python's defaults. `path` is `section.name`.
    #[must_use]
    pub const fn new(path: &'static str, kind: FieldKind) -> Self {
        Self {
            path,
            kind,
            apply: ApplyLevel::Immediate,
            minimum: None,
            maximum: None,
            step: None,
            unit: None,
            choices: &[],
            advanced: false,
            content_vi: false,
            required: false,
            max_length: 200,
            max_items: 200,
            pattern: None,
            slider: false,
        }
    }

    /// The part of the path before the first dot.
    #[must_use]
    pub fn section(&self) -> &'static str {
        self.path
            .split_once('.')
            .map_or(self.path, |(section, _)| section)
    }

    /// The part of the path after the first dot.
    #[must_use]
    pub fn name(&self) -> &'static str {
        self.path.split_once('.').map_or("", |(_, name)| name)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn levels_are_ordered_and_labelled_like_python() {
        assert!(ApplyLevel::Immediate < ApplyLevel::NewSessions);
        assert!(ApplyLevel::NewSessions < ApplyLevel::EngineRestart);
        assert_eq!(ApplyLevel::EngineRestart.label(), "engine_restart");
        assert_eq!(ApplyLevel::NewSessions as u8, 2);
    }

    #[test]
    fn a_path_splits_at_its_first_dot() {
        let field = FieldSpec::new("render.subtitle.font", FieldKind::Str);
        assert_eq!((field.section(), field.name()), ("render", "subtitle.font"));
    }

    #[test]
    fn defaults_match_python() {
        let field = FieldSpec::new("ai.llm_model", FieldKind::Str);
        assert_eq!(field.apply, ApplyLevel::Immediate);
        assert_eq!((field.max_length, field.max_items), (200, 200));
        assert!(field.choices.is_empty() && field.minimum.is_none() && !field.slider);
        assert_eq!(FieldKind::Tags.as_str(), "tags");
    }
}
