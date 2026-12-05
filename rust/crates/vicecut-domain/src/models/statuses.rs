//! The states and kinds of `domain/models.py`, with their Python names.

/// How the 9:16 picture is built from the 16:9 stream.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LayoutKind {
    FacecamStack,
    CenterCrop,
    BlurBackground,
}

impl LayoutKind {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::FacecamStack => "facecam_stack",
            Self::CenterCrop => "center_crop",
            Self::BlurBackground => "blur_background",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MomentStatus {
    Detected,
    Rejected,
    Rendered,
    Failed,
}

impl MomentStatus {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Detected => "detected",
            Self::Rejected => "rejected",
            Self::Rendered => "rendered",
            Self::Failed => "failed",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PublicationStatus {
    Held,
    Queued,
    Published,
    Failed,
}

impl PublicationStatus {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Held => "held",
            Self::Queued => "queued",
            Self::Published => "published",
            Self::Failed => "failed",
        }
    }
}
