//! ViceCut's business rules, ported from `src/vicecut/domain`.
//!
//! Pure code only: no I/O, no async runtime, no clock and no logging. Times come in as arguments.

pub mod cadence;
pub mod errors;
pub mod eta;
pub mod language;
pub mod python_text;
pub mod settings_schema;
pub mod topics;
