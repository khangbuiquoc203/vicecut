# Rust port: glossary

Each domain term of the Python app, what it means, and its name in Rust. Units add terms as they
bring them. Naming rules first, so most terms need no row:

- A Python module `vicecut/<layer>/<name>.py` becomes `rust/crates/vicecut-<layer>/src/<name>.rs`.
- A class keeps its name: `MomentCandidate` stays `MomentCandidate`. A frozen dataclass becomes a
  struct with private fields, a constructor that checks the invariants of `__post_init__` and
  returns `Result`, and `#[derive(Clone, Debug, PartialEq)]`.
- A Python `Enum` becomes a Rust `enum` with the same variant names in CamelCase; its serialized
  value stays the Python value (`#[serde(rename = "...")]`).
- A port (`typing.Protocol` in `application/ports`) becomes a trait of the same name.
- The error hierarchy rooted at `ViceCutError` becomes enums (see below); `isinstance` checks become
  `match`.

| Term (Python) | Meaning | Rust |
| --- | --- | --- |
| `ViceCutError` | Root of every error the app raises on purpose | `vicecut_domain::errors::ViceCutError` (enum) |
| `DomainError` and subclasses (`InvalidTransitionError`, `NotFoundError`, `VersionConflictError`, ...) | A broken business rule | variants of `ViceCutError::Domain(DomainError)` |
| `ExternalServiceError` and subclasses (`RenderError`, `PublishError`, `RateLimitedError`, `LoginRequiredError`, ...) | A tool or service outside the app failed | variants of `ViceCutError::External(ExternalServiceError)` |
| `FollowedChannel` / `Channel` | A YouTube channel the owner follows for GTA VI videos | `Channel` in `channels.rs` |
| `FoundVideo` | A GTA VI video discovery found, not yet scanned | `FoundVideo` |
| `ScannedVideo` | A video the engine already scanned | `ScannedVideo` |
| `MomentCandidate` | A stretch of a video that may be viral, with its signals and score | `MomentCandidate` |
| `SourceSignal` / `SignalPeak` | One evidence source (chat, heatmap, comments, loudness, speech) and its peaks | `SourceSignal`, `SignalPeak` |
| `Region` / `RegionPlan` | Merged time regions picked from the signals | `Region`, `RegionPlan` |
| `Clip` / `ClipVersion` | A rendered 9:16 clip and one render of it | `Clip`, `ClipVersion` |
| `HookCandidate` / `HookDecision` | A Vietnamese opening line for a clip and the policy's verdict on it | `HookCandidate`, `HookDecision` |
| `Publication` | One post of a clip to TikTok (dry run by default) | `Publication` |
| `Job` / `JobProgress` / `StagePlan` | A background job and its staged progress | `Job`, `JobProgress`, `StagePlan` |
| `AppSettings` | All settings kept in the database (ADR 0004 of the project) | `AppSettings` |
| `SecretName` | The name of a value in the Fernet vault; values are never returned | `SecretName` |
| `PasswordHash` | The scrypt hash of the Studio password | `vicecut_domain::passwords::PasswordHash` (same bytes as Python's `hashlib.scrypt`) |
| `HardwareProfile` / `HardwareTier` | The machine's GPU and RAM, and the model tier picked from them | `HardwareProfile`, `HardwareTier` |
| `CadencePolicy` | At most N posts in any rolling 24 h, spaced a minimum apart | `vicecut_domain::cadence::CadencePolicy` |
| `SpeedEstimate` | Remaining-time estimate from a moving average of progress speed | `vicecut_domain::eta::SpeedEstimate` |
| `mentions_gta6` | Whether a title or channel name is about GTA 6 | `vicecut_domain::topics::mentions_gta6` |
| `Account` / `AccountMethod` / `AccountStatus` | A TikTok account Studio posts to, how it signs in, and whether it needs a new login | `vicecut_domain::accounts` (`Account` is built from `AccountFields` with `try_from`) |
| `EngineState` | Stopped, starting, running, stopping or failed, and the moves allowed between them | `vicecut_domain::engine::EngineState` |
| `clip_appeal` | How much a clip should stop a fast scroller: the AI rating, and the picture's action when seen | `vicecut_domain::clip_appeal::clip_appeal` |
| `clips_for` | How many clips a video gives: a set number per hour of video, 1 to 40 | `vicecut_domain::clip_budget::clips_for` |
| `youtube_video_id` | The 11-character id in a YouTube link | `vicecut_domain::scanned_videos::youtube_video_id` |
| `repr`, `str.strip`, `\w` | Python's text rules that answers and error messages depend on | `vicecut_domain::python_text` (ADR-023) |
| `RetryPolicy` / `BackoffState` | How long to wait after the n-th failure in a row, and one key's failures and next try | `vicecut_domain::retry` (`RetryPolicy` is built from `RetryPolicyFields` with `try_from`) |
| `ScreenArea` / `Webcam` / `SceneReport` | Part of the frame as shares, the streamer's webcam (Python's `box` is `bounds`: `box` is a Rust keyword) and face, and what a vision model says a clip shows | `vicecut_domain::screen` |
| `SourceName` / `SignalPeak` / `SourceSignal` / `HeatPoint` | A moment source, a peak it found (with `detail` in insertion order), its whole answer, one bucket of the heatmap | `vicecut_domain::signals` |
| `SettingError` / `InvalidSettingsError` | One broken setting rule (path, code, message), and all of them together | `vicecut_domain::settings_validation::SettingError`, `DomainError::InvalidSettings` |
| `CheckResult` / `HealthReport` / `FixHints` | One health check's verdict, all of them at a time, and the fix worded per platform | `vicecut_domain::health` |
| `min`, `max`, `round`, `sum` | Python's number built-ins, whose NaN, tie and rounding rules differ from Rust's (`sum` is compensated since Python 3.12) | `vicecut_domain::python_math` (ADR-024, ADR-026) |
| `HookCandidate` / `HookStrategy` / `HookDecision` | A hook title to show (a QUOTE of the streamer or a CREATIVE title), how the best one is picked, and what was considered | `vicecut_domain::hooks` (`HookCandidate` is built from `HookCandidateFields`) |
| `MomentCandidate` / `TimeWindow` / `Transcript` / `Verdict` | A moment that may become a clip, a checked span of at most 180 s, transcribed words, the judge's score and copy | `vicecut_domain::models` |
| `JobProgress` / `StageProgress` / `StagePlan` / `ItemProgress` | A job's weighted stages, one stage's state, a stage declared up front, one candidate moment of a multi-clip job | `vicecut_domain::progress` |
| `Metrics` (a read-only `dict`) | The numbers a stage reports, in insertion order, compared without order | `vicecut_domain::progress::Metrics` (ADR-026) |
| `StoragePolicy` / `StoredClip` / `RecordingRetention` / `StorageFullError` | Which finished clips and old recordings to delete, and the refusal when nothing more may go | `vicecut_domain::storage_policy`, `DomainError::StorageFull` |
