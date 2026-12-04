//! ViceCut's subject is GTA 6, and its audience is Vietnamese streamers and YouTubers
//! (`domain/topics.py`).

use std::sync::LazyLock;

use regex::Regex;

/// "gta 6", "gta6", "gta vi", "gtavi", "grand theft auto 6/vi". "gta v" and "gta 5" do not match.
/// Python's `re` with a `str` pattern is Unicode-aware, like the `regex` crate: `\s`, `\b` and
/// case folding agree on the recorded titles (`tests/fixtures/topics.json`).
static GTA6: LazyLock<Regex> = LazyLock::new(|| {
    #[expect(
        clippy::expect_used,
        reason = "a constant pattern, compiled by every test run"
    )]
    Regex::new(r"(?i)gta\s*[-_]?\s*(?:6|vi)\b|gta6\b|gtavi\b|grand\s+theft\s+auto\s+(?:6|vi)\b")
        .expect("the GTA 6 pattern compiles")
});

pub const DEFAULT_DISCOVERY_QUERIES: [&str; 4] = [
    "gta 6 live việt nam",
    "livestream gta 6 việt",
    "chơi gta 6 trực tiếp",
    "gta vi stream việt nam",
];
/// Searches for videos (finished live streams and uploads), sorted by upload date (ADR 0008).
pub const DEFAULT_VIDEO_QUERIES: [&str; 5] = [
    "gta 6 việt nam",
    "chơi gta 6",
    "gta 6 tập",
    "gta 6 trực tiếp",
    "gta vi việt nam",
];
pub const DEFAULT_BASE_HASHTAGS: [&str; 4] = ["#gta6", "#gtavi", "#xuhuong", "#fyp"];
pub const DEFAULT_GAME_VOCABULARY: [&str; 7] = [
    "GTA 6",
    "GTA VI",
    "Vice City",
    "Jason",
    "Lucia",
    "Leonida",
    "anh em",
];
pub const DEFAULT_CREDIT: &str = "🎮 GTA 6 · {streamer}";

/// True when a title or channel name is about GTA 6, not another game.
#[must_use]
pub fn mentions_gta6(text: &str) -> bool {
    GTA6.is_match(text)
}
