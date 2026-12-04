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
| `PasswordHash` | The scrypt hash of the Studio password | `PasswordHash` |
| `HardwareProfile` / `HardwareTier` | The machine's GPU and RAM, and the model tier picked from them | `HardwareProfile`, `HardwareTier` |
| `CadencePolicy` | At most N posts in any rolling 24 h, spaced a minimum apart | `vicecut_domain::cadence::CadencePolicy` |
| `SpeedEstimate` | Remaining-time estimate from a moving average of progress speed | `vicecut_domain::eta::SpeedEstimate` |
| `mentions_gta6` | Whether a title or channel name is about GTA 6 | `vicecut_domain::topics::mentions_gta6` |
