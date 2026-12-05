//! ViceCut's business rules, ported from `python/src/vicecut/domain`.
//!
//! Pure code only: no I/O, no async runtime, no clock and no logging. Times come in as arguments.

pub mod accounts;
pub mod cadence;
pub mod clip_appeal;
pub mod clip_budget;
pub mod engine;
pub mod errors;
pub mod eta;
pub mod health;
pub mod hooks;
pub mod language;
pub mod models;
pub mod passwords;
pub mod progress;
pub mod python_math;
pub mod python_text;
pub mod retry;
pub mod scanned_videos;
pub mod screen;
pub mod settings_schema;
pub mod settings_validation;
pub mod signals;
pub mod storage_policy;
pub mod topics;
