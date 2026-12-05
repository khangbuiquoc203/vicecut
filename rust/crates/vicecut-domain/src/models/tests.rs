//! Translated from `python/tests/unit/test_domain.py::TestModels`, plus the derived values.

use super::*;

fn verdict(viral_score: i64) -> Result<Verdict, DomainError> {
    Verdict::try_from(VerdictFields {
        viral_score,
        hook: String::new(),
        caption: String::new(),
        hashtags: Vec::new(),
        category: String::new(),
        reason: String::new(),
    })
}

fn word(text: &str) -> Word {
    Word {
        text: text.to_owned(),
        start: 0.0,
        end: 0.1,
    }
}

#[test]
fn window_rejects_invalid_ranges() {
    let backwards = TimeWindow::new(10.0, 5.0).err();
    assert_eq!(
        backwards,
        Some(DomainError::Invariant("invalid window [10.0, 5.0]".into()))
    );
    let long = TimeWindow::new(0.0, 500.0).err();
    assert_eq!(
        long,
        Some(DomainError::Invariant("window too long: 500.0s".into()))
    );
    assert!(TimeWindow::new(-1.0, 5.0).is_err());
    assert!(
        TimeWindow::new(0.0, f64::NAN).is_ok(),
        "Python's checks let a NaN end through"
    );
}

#[test]
fn windows_overlap_only_when_they_share_time() -> Result<(), DomainError> {
    let a = TimeWindow::new(10.0, 20.0)?;
    assert!(a.overlaps(&TimeWindow::new(19.0, 30.0)?));
    let next = TimeWindow::new(20.0, 30.0)?;
    assert!(!a.overlaps(&next), "touching is not overlapping");
    assert!(!next.overlaps(&a), "either way round");
    assert_eq!(a.duration(), 10.0);
    Ok(())
}

#[test]
fn verdict_score_bounds() -> Result<(), DomainError> {
    assert_eq!(
        verdict(11).err(),
        Some(DomainError::Invariant(
            "viral_score out of range: 11".into()
        ))
    );
    assert!(verdict(-1).is_err());
    assert!(verdict(7)?.is_publishable(7));
    assert!(!verdict(6)?.is_publishable(7));
    Ok(())
}

#[test]
fn transcript_text_strips_every_word() {
    let transcript = Transcript {
        words: vec![word(" anh "), word("em\u{1c}"), word(""), word("ơi")],
        language: "vi".into(),
        lines: Vec::new(),
        alternatives: Vec::new(),
    };
    assert_eq!(transcript.text(), "anh em  ơi");
}

#[test]
fn a_stream_links_to_its_video_and_names_keep_python_values() {
    let stream = LiveStream {
        video_id: "dQw4w9WgXcQ".into(),
        channel: Channel {
            channel_id: "UC1".into(),
            handle: "@a".into(),
            name: "A".into(),
            auto_discovered: false,
        },
        title: String::new(),
        is_live: false,
        concurrent_viewers: 0,
        duration_s: 0.0,
    };
    assert_eq!(stream.url(), "https://www.youtube.com/watch?v=dQw4w9WgXcQ");
    assert_eq!(LayoutKind::FacecamStack.as_str(), "facecam_stack");
    assert_eq!(MomentStatus::Rendered.as_str(), "rendered");
    assert_eq!(PublicationStatus::Held.as_str(), "held");
}
