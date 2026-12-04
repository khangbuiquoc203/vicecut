//! Lightweight Vietnamese text detection for discovery filtering (`domain/language.py`).

use std::sync::LazyLock;

use regex::Regex;

/// Letters that exist in Vietnamese but not in plain ASCII English text, in either case.
static VIETNAMESE_CHARS: LazyLock<Regex> = LazyLock::new(|| {
    #[expect(
        clippy::expect_used,
        reason = "a constant pattern, compiled by every test run"
    )]
    Regex::new("(?i)[ăâđêôơưàảãạáằẳẵặắầẩẫậấèẻẽẹéềểễệếìỉĩịíòỏõọóồổỗộốờởỡợớùủũụúừửữựứỳỷỹỵý]")
        .expect("the Vietnamese letters pattern compiles")
});

/// Vietnamese-specific letters a text needs to count as Vietnamese.
const MIN_HITS: usize = 2;
/// Words an English phrase needs, and the share of them that must be common English words.
const MIN_WORDS: usize = 4;
const MIN_RATIO: f64 = 0.4;

const ENGLISH_WORDS: [&str; 60] = [
    "the", "you", "there", "is", "are", "to", "of", "and", "it", "this", "that", "what", "no",
    "one", "them", "out", "for", "other", "guy", "make", "room", "get", "got", "go", "here", "my",
    "your", "we", "they", "he", "she", "him", "her", "me", "not", "do", "did", "don't", "can't",
    "i'm", "it's", "on", "in", "with", "right", "now", "just", "like", "fuck", "fucking", "shit",
    "man", "come", "back", "up", "off", "from", "have", "has", "was",
];

/// True if the text contains at least two Vietnamese-specific letters.
#[must_use]
pub fn looks_vietnamese(text: &str) -> bool {
    VIETNAMESE_CHARS.find_iter(text).nth(MIN_HITS - 1).is_some()
}

/// True for a phrase that is clearly English (e.g. game NPC dialogue in a Vietnamese stream):
/// enough words, no Vietnamese-specific letters, many common English words.
#[must_use]
pub fn looks_english(text: &str) -> bool {
    let words: Vec<String> = text
        .split(py_isspace)
        .map(|w| {
            w.trim_matches(['.', ',', '!', '?', '"', '\''])
                .to_lowercase()
        })
        .filter(|w| !w.is_empty())
        .collect();
    if words.len() < MIN_WORDS || VIETNAMESE_CHARS.is_match(text) {
        return false;
    }
    let common = words
        .iter()
        .filter(|w| ENGLISH_WORDS.contains(&w.as_str()))
        .count();
    #[expect(
        clippy::cast_precision_loss,
        reason = "word counts of one phrase are far below 2^52"
    )]
    let ratio = common as f64 / words.len() as f64;
    ratio >= MIN_RATIO
}

/// Python's `str.isspace`, which `str.split()` splits on: Unicode `White_Space` plus the
/// separators U+001C to U+001F, which Rust's `char::is_whitespace` leaves out.
fn py_isspace(c: char) -> bool {
    c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)
}
