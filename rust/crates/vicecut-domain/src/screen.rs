//! What is on the screen of a clip (`domain/screen.py`): the streamer's webcam (where it is) and
//! what the picture shows.
//!
//! Areas are shares of the frame (0-1), so a webcam found on the small copy of a video used to
//! choose the clips still fits the full-quality copy the clip is rendered from.

use std::fmt;

use crate::errors::DomainError;
use crate::python_math::py_round;
use crate::python_text::py_float_repr;

/// A "this is not the game" answer from the picture check counts only when the model is this
/// sure.
pub const MIN_GAME_CONFIDENCE: f64 = 0.6;
/// Rounding slack at the frame's right and bottom edges.
const EDGE: f64 = 1e-6;

/// A point as shares of the frame.
pub type Point = (f64, f64);

/// A frame or a box in pixels.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Pixels {
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
}

/// Width and height of a frame in pixels.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FrameSize {
    pub width: u32,
    pub height: u32,
}

/// Part of the frame, as shares of its width and height.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ScreenArea {
    x: f64,
    y: f64,
    w: f64,
    h: f64,
}

impl ScreenArea {
    /// # Errors
    /// `DomainError::Invariant` for an empty or negative area, or one that runs off the frame.
    /// The comparisons are Python's, so a NaN passes as it does there.
    pub fn new(x: f64, y: f64, w: f64, h: f64) -> Result<Self, DomainError> {
        let area = Self { x, y, w, h };
        if w <= 0.0 || h <= 0.0 || x < 0.0 || y < 0.0 {
            return Err(DomainError::Invariant(format!(
                "empty or negative screen area {area}"
            )));
        }
        if x + w > 1.0 + EDGE || y + h > 1.0 + EDGE {
            return Err(DomainError::Invariant(format!(
                "screen area {area} runs off the frame"
            )));
        }
        Ok(area)
    }

    /// # Errors
    /// As [`ScreenArea::new`]; also for a frame of 0 pixels, where Python divides by zero.
    pub fn of_pixels(pixels: Pixels, frame: FrameSize) -> Result<Self, DomainError> {
        if frame.width == 0 || frame.height == 0 {
            return Err(DomainError::Invariant(format!(
                "a frame of {}x{} pixels has no area",
                frame.width, frame.height
            )));
        }
        let (width, height) = (f64::from(frame.width), f64::from(frame.height));
        Self::new(
            f64::from(pixels.x) / width,
            f64::from(pixels.y) / height,
            f64::from(pixels.w) / width,
            f64::from(pixels.h) / height,
        )
    }

    /// The area in pixels of `frame`, rounded half to even as Python's `round`.
    #[must_use]
    pub fn pixels(&self, frame: FrameSize) -> Pixels {
        let scale = |share: f64, size: u32| {
            let rounded = py_round(share * f64::from(size)).unwrap_or(0);
            u32::try_from(rounded).unwrap_or(0)
        };
        Pixels {
            x: scale(self.x, frame.width),
            y: scale(self.y, frame.height),
            w: scale(self.w, frame.width),
            h: scale(self.h, frame.height),
        }
    }

    #[must_use]
    pub fn centre(&self) -> Point {
        (self.x + self.w / 2.0, self.y + self.h / 2.0)
    }

    #[must_use]
    pub fn holds(&self, (px, py): Point) -> bool {
        self.x <= px && px <= self.x + self.w && self.y <= py && py <= self.y + self.h
    }

    #[must_use]
    pub fn x(&self) -> f64 {
        self.x
    }

    #[must_use]
    pub fn y(&self) -> f64 {
        self.y
    }

    #[must_use]
    pub fn w(&self) -> f64 {
        self.w
    }

    #[must_use]
    pub fn h(&self) -> f64 {
        self.h
    }
}

/// The dataclass `repr` Python prints in messages: `ScreenArea(x=0.1, y=0.2, w=0.3, h=0.4)`.
impl fmt::Display for ScreenArea {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "ScreenArea(x={}, y={}, w={}, h={})",
            py_float_repr(self.x),
            py_float_repr(self.y),
            py_float_repr(self.w),
            py_float_repr(self.h)
        )
    }
}

/// The webcam overlay of a video (Python's `box`) and the streamer's face in it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Webcam {
    bounds: ScreenArea,
    face: ScreenArea,
}

impl Webcam {
    /// # Errors
    /// `DomainError::Invariant` when the centre of the face is outside the webcam.
    pub fn new(bounds: ScreenArea, face: ScreenArea) -> Result<Self, DomainError> {
        if !bounds.holds(face.centre()) {
            return Err(DomainError::Invariant(format!(
                "face {face} is not inside the webcam {bounds}"
            )));
        }
        Ok(Self { bounds, face })
    }

    #[must_use]
    pub fn bounds(&self) -> ScreenArea {
        self.bounds
    }

    #[must_use]
    pub fn face(&self) -> ScreenArea {
        self.face
    }
}

/// What a [`SceneReport`] is made from; `SceneReport::try_from` checks it.
#[derive(Clone, Debug, PartialEq)]
pub struct SceneReportFields {
    pub game: String,
    pub is_target_game: bool,
    pub confidence: f64,
    /// May be wrong in its details (a vision model invents some): context, never a fact to quote.
    pub description: String,
    /// How much happens on screen, 0-10; `None` when not rated.
    pub action: Option<i64>,
}

/// What an AI that sees the frames says a clip shows.
#[derive(Clone, Debug, PartialEq)]
pub struct SceneReport {
    fields: SceneReportFields,
}

impl TryFrom<SceneReportFields> for SceneReport {
    type Error = DomainError;

    fn try_from(fields: SceneReportFields) -> Result<Self, DomainError> {
        if !(0.0..=1.0).contains(&fields.confidence) {
            let confidence = py_float_repr(fields.confidence);
            return Err(DomainError::Invariant(format!(
                "confidence {confidence} is not a share"
            )));
        }
        if let Some(action) = fields.action.filter(|a| !(0..=10).contains(a)) {
            return Err(DomainError::Invariant(format!(
                "action {action} is off the 0-10 scale"
            )));
        }
        Ok(Self { fields })
    }
}

impl SceneReport {
    #[must_use]
    pub fn fields(&self) -> &SceneReportFields {
        &self.fields
    }

    #[must_use]
    pub fn shows_other_game(&self) -> bool {
        !self.fields.is_target_game && self.fields.confidence >= MIN_GAME_CONFIDENCE
    }
}

#[cfg(test)]
mod tests;
