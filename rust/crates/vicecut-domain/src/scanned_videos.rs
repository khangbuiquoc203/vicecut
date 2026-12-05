//! Every past video is scanned once (`domain/scanned_videos.py`): a finished scan is recorded, and
//! a link to a video that was scanned before is skipped (manual or automatic). A scan that failed
//! is not recorded, so the video can be scanned again.

use jiff::Timestamp;

use crate::errors::DomainError;
use crate::python_text::{py_is_word, py_repr, py_strip};

/// YouTube video ids are 11 characters.
const ID_LEN: usize = 11;
/// How much of a refused link the error message quotes.
const QUOTED_CHARS: usize = 100;

/// The video id in `watch?v=ID` (anywhere in the query), `youtu.be/ID`, `/live/ID` or
/// `/shorts/ID`.
///
/// Python matches `^https://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|live/|shorts/)|
/// youtu\.be/)([\w-]{11})(?![\w-])`. The `regex` crate has no look-ahead and its `\w` is not
/// Python's, so the match is written out; `tests/fixtures/wave1.json` pins it.
///
/// # Errors
/// `DomainError::Invariant` when the text is not a link to a YouTube video.
pub fn youtube_video_id(url: &str) -> Result<String, DomainError> {
    video_id_in(py_strip(url))
        .map(str::to_owned)
        .ok_or_else(|| {
            let quoted: String = url.chars().take(QUOTED_CHARS).collect();
            DomainError::Invariant(format!(
                "not a link to a YouTube video: {}",
                py_repr(&quoted)
            ))
        })
}

fn video_id_in(url: &str) -> Option<&str> {
    let host = url.strip_prefix("https://")?;
    let host = host
        .strip_prefix("www.")
        .or_else(|| host.strip_prefix("m."))
        .unwrap_or(host);
    if let Some(path) = host.strip_prefix("youtube.com/") {
        if let Some(query) = path.strip_prefix("watch?") {
            return id_in_query(query);
        }
        let id = path
            .strip_prefix("live/")
            .or_else(|| path.strip_prefix("shorts/"))?;
        return id_at(id);
    }
    id_at(host.strip_prefix("youtu.be/")?)
}

/// `(?:.*&)?v=ID`: the greedy `.*` tries the last `&` of the first line first, then the earlier
/// ones, then the start of the query.
fn id_in_query(query: &str) -> Option<&str> {
    let first_line = query.split('\n').next().unwrap_or_default();
    let after_ampersands = first_line.match_indices('&').rev().map(|(i, _)| i + 1);
    after_ampersands
        .chain(std::iter::once(0))
        .find_map(|start| id_at(query.get(start..)?.strip_prefix("v=")?))
}

/// Exactly 11 id characters at the start of `text`, not followed by a 12th.
fn id_at(text: &str) -> Option<&str> {
    let mut chars = text.char_indices();
    let mut end = 0;
    for _ in 0..ID_LEN {
        let (i, c) = chars.next()?;
        if !is_id_char(c) {
            return None;
        }
        end = i + c.len_utf8();
    }
    match chars.next() {
        Some((_, c)) if is_id_char(c) => None,
        _ => text.get(..end),
    }
}

fn is_id_char(c: char) -> bool {
    c == '-' || py_is_word(c)
}

/// A finished scan of one video.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ScannedVideo {
    video_id: String,
    title: String,
    clips: u32,
    scanned_at: Timestamp,
}

impl ScannedVideo {
    /// `clips` is the number of clips the scan made: 0 is a finished scan too (nothing stood out).
    ///
    /// # Errors
    /// `DomainError::Invariant` for an empty id or a negative clip count.
    pub fn new(
        video_id: String,
        title: String,
        clips: i64,
        scanned_at: Timestamp,
    ) -> Result<Self, DomainError> {
        match u32::try_from(clips) {
            Ok(clips) if !video_id.is_empty() => Ok(Self {
                video_id,
                title,
                clips,
                scanned_at,
            }),
            _ => Err(DomainError::Invariant(format!(
                "invalid scan record {} ({clips} clips)",
                py_repr(&video_id)
            ))),
        }
    }

    #[must_use]
    pub fn video_id(&self) -> &str {
        &self.video_id
    }

    #[must_use]
    pub fn title(&self) -> &str {
        &self.title
    }

    #[must_use]
    pub fn clips(&self) -> u32 {
        self.clips
    }

    #[must_use]
    pub fn scanned_at(&self) -> Timestamp {
        self.scanned_at
    }
}

#[cfg(test)]
mod tests {
    //! Translated from `python/tests/unit/domain/test_scanned_videos.py`.
    use super::*;

    const ID: &str = "pqUB-DF_9yA";

    #[test]
    fn the_video_id_is_read_from_any_youtube_link() {
        for url in [
            "https://www.youtube.com/watch?v=pqUB-DF_9yA",
            "https://www.youtube.com/watch?feature=share&v=pqUB-DF_9yA&t=60",
            "https://youtube.com/live/pqUB-DF_9yA?si=x",
            "https://youtu.be/pqUB-DF_9yA?t=10",
            "https://www.youtube.com/shorts/pqUB-DF_9yA",
        ] {
            assert_eq!(youtube_video_id(url).as_deref(), Ok(ID), "{url}");
        }
    }

    #[test]
    fn a_link_without_a_video_is_refused() {
        for url in [
            "https://www.youtube.com/@AnhBaGaming",
            "https://youtu.be/",
            "https://x.com/v=1",
        ] {
            assert!(youtube_video_id(url).is_err(), "{url}");
        }
    }

    #[test]
    fn a_scan_record_needs_an_id_and_a_clip_count() {
        let at = Timestamp::UNIX_EPOCH;
        let video = ScannedVideo::new(ID.into(), "GTA 6 #2".into(), 5, at).expect("valid");
        assert_eq!(video.clips(), 5);
        assert_eq!(
            ScannedVideo::new(String::new(), "GTA 6 #2".into(), 5, at),
            Err(DomainError::Invariant(
                "invalid scan record '' (5 clips)".into()
            ))
        );
        assert!(ScannedVideo::new(ID.into(), "GTA 6 #2".into(), -1, at).is_err());
    }
}
