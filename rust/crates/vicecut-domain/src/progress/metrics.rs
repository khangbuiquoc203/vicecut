//! The numbers a stage reports (`Metrics` of `domain/progress.py`, a read-only `dict`).

/// Metric names the UI knows how to format; other names are shown as plain numbers.
pub const BYTES_DONE: &str = "bytes_done";
pub const BYTES_TOTAL: &str = "bytes_total";
pub const BYTES_PER_S: &str = "bytes_per_s";
pub const MESSAGES: &str = "messages";
pub const SECONDS_DONE: &str = "seconds_done";
pub const SECONDS_TOTAL: &str = "seconds_total";
pub const SPEED_X: &str = "speed_x";

/// Named numbers that behave like a Python `dict`: insertion order is kept (it is the order
/// they are stored and sent in), a repeated name keeps its first place and its last value, and
/// two sets of metrics are equal when they hold the same names and values in any order.
#[derive(Clone, Debug, Default)]
pub struct Metrics {
    entries: Vec<(String, f64)>,
}

impl Metrics {
    #[must_use]
    pub fn from_pairs(pairs: impl IntoIterator<Item = (String, f64)>) -> Self {
        let mut entries: Vec<(String, f64)> = Vec::new();
        for (name, value) in pairs {
            match entries.iter_mut().find(|(known, _)| *known == name) {
                Some(entry) => entry.1 = value,
                None => entries.push((name, value)),
            }
        }
        Self { entries }
    }

    #[must_use]
    pub fn get(&self, name: &str) -> Option<f64> {
        self.entries
            .iter()
            .find(|(known, _)| known == name)
            .map(|&(_, value)| value)
    }

    pub fn iter(&self) -> impl Iterator<Item = (&str, f64)> {
        self.entries
            .iter()
            .map(|(name, value)| (name.as_str(), *value))
    }

    #[must_use]
    pub fn len(&self) -> usize {
        self.entries.len()
    }

    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }
}

impl PartialEq for Metrics {
    fn eq(&self, other: &Self) -> bool {
        self.len() == other.len()
            && self
                .iter()
                .all(|(name, value)| other.get(name) == Some(value))
    }
}
