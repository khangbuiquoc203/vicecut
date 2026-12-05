//! Core domain types, the ubiquitous language of the system (`domain/models.py`).
//!
//! Time convention: every `t`, `start` and `end` on a stream is a position on that stream's own
//! timeline in seconds. For a past broadcast (VOD) it is the video offset; for a live stream it is
//! the Unix epoch. Footage sources know how to map that timeline to media.

use std::path::PathBuf;

use jiff::Timestamp;

use crate::errors::DomainError;
use crate::python_text::py_strip;

mod statuses;
mod window;

pub use statuses::{LayoutKind, MomentStatus, PublicationStatus};
pub use window::{MAX_WINDOW_SECONDS, TimeWindow};

/// A YouTube channel we may watch.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Channel {
    pub channel_id: String,
    pub handle: String,
    pub name: String,
    pub auto_discovered: bool,
}

/// A live (or past live) YouTube broadcast.
#[derive(Clone, Debug, PartialEq)]
pub struct LiveStream {
    pub video_id: String,
    pub channel: Channel,
    pub title: String,
    pub is_live: bool,
    pub concurrent_viewers: i64,
    /// A past broadcast's length; 0 = unknown (live, or not reported).
    pub duration_s: f64,
}

impl LiveStream {
    #[must_use]
    pub fn url(&self) -> String {
        format!("https://www.youtube.com/watch?v={}", self.video_id)
    }
}

/// One chat message positioned on the stream timeline.
#[derive(Clone, Debug, PartialEq)]
pub struct ChatMessage {
    pub t: f64,
    pub author: String,
    pub text: String,
    pub is_paid: bool,
}

/// A chat message positioned relative to the clip start (seconds).
#[derive(Clone, Debug, PartialEq)]
pub struct ChatLine {
    pub offset_s: f64,
    pub author: String,
    pub text: String,
}

/// A chat-detected moment that may become a clip.
///
/// `spike_offset_s`: when the chat burst happens, counted from the clip start; the punchline is
/// usually a few seconds before it. `chat_lines`: timed sample of the reaction.
#[derive(Clone, Debug, PartialEq)]
pub struct MomentCandidate {
    pub id: String,
    pub stream: LiveStream,
    pub window: TimeWindow,
    pub chat_score: f64,
    /// Signal name and value, in insertion order (a Python `dict`).
    pub signals: Vec<(String, f64)>,
    pub chat_sample: Vec<String>,
    pub spike_offset_s: f64,
    pub chat_lines: Vec<ChatLine>,
    /// Comments that name this moment (untrusted text).
    pub viewer_comments: Vec<String>,
}

/// A transcribed word, times relative to the clip start.
#[derive(Clone, Debug, PartialEq)]
pub struct Word {
    pub text: String,
    pub start: f64,
    pub end: f64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Transcript {
    pub words: Vec<Word>,
    pub language: String,
    /// Subtitle lines chosen by meaning (AI review). Empty: the renderer splits lines itself.
    pub lines: Vec<Vec<Word>>,
    /// Texts of the same audio from other recognisers (ensemble), for the AI reviewer.
    pub alternatives: Vec<String>,
}

impl Transcript {
    /// The words, each stripped, joined by one space.
    #[must_use]
    pub fn text(&self) -> String {
        let words: Vec<&str> = self.words.iter().map(|w| py_strip(&w.text)).collect();
        py_strip(&words.join(" ")).to_owned()
    }
}

/// What a [`Verdict`] is made from.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct VerdictFields {
    pub viral_score: i64,
    pub hook: String,
    pub caption: String,
    pub hashtags: Vec<String>,
    pub category: String,
    pub reason: String,
}

/// The judge's decision about a moment, plus the copy to publish with it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Verdict {
    fields: VerdictFields,
}

impl TryFrom<VerdictFields> for Verdict {
    type Error = DomainError;

    fn try_from(fields: VerdictFields) -> Result<Self, DomainError> {
        if !(0..=10).contains(&fields.viral_score) {
            return Err(DomainError::Invariant(format!(
                "viral_score out of range: {}",
                fields.viral_score
            )));
        }
        Ok(Self { fields })
    }
}

impl Verdict {
    #[must_use]
    pub fn fields(&self) -> &VerdictFields {
        &self.fields
    }

    #[must_use]
    pub fn is_publishable(&self, min_score: i64) -> bool {
        self.fields.viral_score >= min_score
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct RenderedClip {
    pub moment_id: String,
    pub path: PathBuf,
    pub duration_s: f64,
    pub layout: LayoutKind,
}

/// Everything needed to publish one clip.
#[derive(Clone, Debug, PartialEq)]
pub struct ProducedClip {
    pub candidate: MomentCandidate,
    pub clip: RenderedClip,
    pub verdict: Verdict,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Publication {
    pub id: String,
    pub moment_id: String,
    pub account: String,
    pub clip_path: PathBuf,
    pub caption: String,
    pub status: PublicationStatus,
    pub created_at: Timestamp,
    pub published_at: Option<Timestamp>,
    pub remote_ref: Option<String>,
    pub error: Option<String>,
}

#[cfg(test)]
mod tests;
