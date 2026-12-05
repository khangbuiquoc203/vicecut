# Rust port: decisions

The source of truth for the Rust port of ViceCut. One ADR per decision, numbered in order, never
renumbered. A changed decision gets a new ADR that supersedes the old one.

## ADR-001: Port every runtime entry point, keep the dev scripts in Python
Status: accepted (2026-12-04)
Context: `analyze --whole-app` finds the `vicecut` CLI (15 commands), the Studio server
(77 API operations, FastAPI + uvicorn), the background job worker it runs, the TikTok OAuth
callback server, and eight scripts under `scripts/` (release build, changelog notes, config docs,
brand assets, screenshots, social preview, third-party notices).
Decision: The Rust binary covers the CLI, the server, the worker and the OAuth callback.
`scripts/` stays in Python: those are maintainer tools, not features of the app.
Consequences: "100 % parity" means every CLI command, every API operation and every job kind.
The scripts keep working against the Python package until a later ADR says otherwise.

## ADR-002: The React web UI is kept as is
Status: accepted (2026-12-04)
Context: `web/` is a React app built to `web/dist` and typed from `web/openapi.json`.
Decision: The UI is a `keep` unit. The Rust server serves the same `web/dist` and generates an
`openapi.json` equal to the Python one (utoipa), so `npm run gen:api` produces no diff.
Consequences: No UI change is part of the port. A contract difference is a port bug, unless a
later ADR approves it.

## ADR-003: Equivalence bar: equal after normalizing
Status: accepted (2026-12-04)
Context: Pydantic and serde cannot produce the same validation error text; JSON key order and
float printing differ between the runtimes.
Decision: API responses must be equal after normalizing JSON key order. Status codes, the RFC 9457
problem shape (`type`, `title`, `status`, `code`, `detail` when the Python detail is fixed text),
`Retry-After`, cookie attributes and `Content-Type` must be identical. The text of 422
validation errors may differ; their status and `code` may not. Floats compare with a tolerance of
`1e-9`. CLI commands keep their exit codes and their stdout; log lines may differ.
Consequences: `record` and `app record` run with `--float-tolerance 1e-9`; the verdict flags are
not loosened beyond this without the owner.

## ADR-004: Share the data on disk with the Python app
Status: accepted (2026-12-04)
Context: Users have a `config.toml`, a SQLite database with numbered migrations (checksummed by
`adapters/storage/sqlite/migrator.py`), a Fernet secret vault, `data/auth.json` with a scrypt hash,
and environment variables and CLI flags documented in `docs/`.
Decision: The Rust binary reads and writes the same files in the same places: the same migrations
and checksums, Fernet tokens either side can open, the same scrypt parameters, the same
environment variables and CLI flags.
Consequences: A user can switch between the two binaries without migrating. A schema change needs
a migration both sides apply, until the Python app is retired.

## ADR-005: Base stack
Status: accepted (2026-12-04)
Context: `analyze` lists fastapi and uvicorn with no Rust equivalent, pydantic, cryptography,
numpy and PIL with partial ones.
Decision: tokio + axum for HTTP, rusqlite for SQLite (run through `spawn_blocking`), serde + garde
for parsing and validation, the `fernet` crate for the vault, the `scrypt` crate for passwords,
utoipa for OpenAPI, clap for the CLI. The heavy dependencies (faster-whisper, yt-dlp,
chat-downloader, Playwright, OpenCV, PyAV, pyvi, numpy) are researched into `rust/research/` and
decided in later ADRs.
Consequences: Only the parts of fastapi and uvicorn the app uses are rebuilt, proved by recorded
cases.

## ADR-006: Hexagonal layout as a cargo workspace
Status: accepted (2026-12-04)
Context: The Python app is Hexagonal (`domain <- application <- adapters <- bootstrap`), enforced by
import-linter.
Decision: `rust/` is a cargo workspace with the crates `vicecut-domain`, `vicecut-application`,
`vicecut-adapters` and `vicecut-bootstrap` (the `vicecut` binary), so crate dependencies enforce
the same boundaries. The Rust code follows the project's clean-code rules, adapted for Rust in `docs/development.md`:
`cargo fmt`, `clippy -D warnings`, no `unwrap`/`expect`/`panic!` outside tests, functions of at
most 25 lines, modules of at most 250 lines. `docs/adr/0015-rust-port.md` records this for the
project.
Consequences: Each Python module maps to a Rust module of the same name in the matching crate
(see `GLOSSARY.md`).

## ADR-007: Targets
Status: accepted (2026-12-04)
Context: Production is Windows x64 with CUDA; the Docker image ships linux amd64 and arm64; macOS
arm64 is supported by the Python release.
Decision: Windows x64, Linux x64 and arm64, macOS arm64. Rust stable; the MSRV is the stable
release current when the workspace is created (1.100). Rust CI runs fmt, clippy, test and
cargo-deny on the three systems. The Rust Docker image gets its own tag and does not replace the
Python image before cutover.
Consequences: Native dependencies must build on all four targets, or have a documented fallback.

## ADR-008: Checkpoints
Status: accepted (2026-12-04)
Decision: Stop for the owner's go-ahead after each wave of the plan, with units done, gate results
and the front door's fallback rate. Waves 0 to 3 (small, pure domain units) share one checkpoint.

## ADR-009: Cutover: strangler, then switch at full parity
Status: superseded by ADR-025 (2026-12-05)
Decision: An axum front door serves the routes already ported and proxies the rest to the Python
app; `app shadow` compares the two. The Python app stays the official one until parity is
complete: fallback 0, `obligations --check` empty, the 50 E2E tests green against the Rust binary.
Then v0.2.0 ships with Rust as the main app.
Consequences: Python is paused: maintenance and security fixes only, until cutover.
Superseded by ADR-025: there is no cutover; the strangler front door and `app shadow` stay as
the way each route is proved.

## ADR-010: Git workflow
Status: accepted (2026-12-04)
Decision: One branch per wave (`rust/wave-N`), merged through a pull request once CI is green.
Small Conventional Commits with the `rust` scope, e.g. `feat(rust): port domain/scoring`.

## ADR-011: Speech-to-text with ct2rs, pure Rust before cutover
Status: accepted (2026-12-04)
Context: faster-whisper runs CTranslate2 with `word_timestamps`, `vad_filter` and `initial_prompt`
(`adapters/media/transcriber.py:77-82`). `ct2rs` 0.11.4 (MIT) runs the same engine and model files and
returns word timings, but builds a fixed prompt (`whisper.rs:420`: no initial prompt) and has no
voice-activity filter ([research/faster-whisper.md](research/faster-whisper.md)).
Decision: `ct2rs`, extended for the initial prompt, plus `ort` running the Silero VAD model. While
other units are ported, the transcriber may stay a Python helper run as a subprocess (argument list,
timeout, tree kill). Before cutover (v0.2.0) it is pure Rust.
Consequences: `ort` is still a release candidate (2.0.0-rc.15): pin it exactly.

## ADR-012: Word timings may differ by 0.05 s
Status: accepted (2026-12-04)
Context: ADR-003's tolerance of 1e-9 cannot hold for speech recognition across two implementations.
Decision: Transcript text must be equal; word start and end times may differ by at most 0.05 s,
compared on CPU int8. This exception covers transcription only.

## ADR-013: yt-dlp stays an external program
Status: accepted (2026-12-04)
Context: ViceCut calls yt-dlp as a Python library (`adapters/youtube/audio_track.py:32`,
`chat.py:114`), past-video chat included (the `live_chat` subtitle). The `yt-dlp` crate is
GPL-3.0-only.
Decision: Run the upstream yt-dlp binary as a subprocess (`-J`, `--load-info-json`,
`--progress-template` with `--newline`); fetch byte ranges with reqwest. The Docker image ships a
pinned yt-dlp; installed copies need yt-dlp on PATH, and the Health screen warns when it is old.
Consequences: The option-to-flag table in [research/yt-dlp.md](research/yt-dlp.md) is part of the
port and is checked by recording the command lines.

## ADR-014: Live chat read natively
Status: accepted (2026-12-04)
Context: chat-downloader (last release 2023) reads the chat of a stream on air (`chat.py:128-147`).
Decision: A Rust polling loop on YouTube's public chat endpoints with continuation tokens, through
the allowlisted client; no sign-in, no captcha handling. Membership and gift items keep counting as
chat messages, as now.

## ADR-015: Browser publishing with chromiumoxide
Status: accepted (2026-12-04)
Context: TikTok browser publishing uses Playwright; `playwright` on crates.io stopped at 0.0.20
(2022).
Decision: `chromiumoxide` 0.9.1 with a small page driver; files attached with
`DOM.setFileInputFiles`; the existing browser profiles are reused; no stealth or fingerprint tricks.
Chromium: Playwright's downloaded Chromium when present, else the system Chrome or Edge.

## ADR-016: Webcam and face detection without OpenCV
Status: accepted (2026-12-04)
Context: cv2 runs YuNet (`face_detection_yunet_2023mar.onnx`, input fixed at `[1, 3, 640, 640]`) and
edge and contour steps.
Decision: `ort` runs YuNet with OpenCV's decoding and overlap removal ported; `imageproc` does Canny,
dilation and connected components; frames come from ffmpeg. The final verdict (webcam or not, and
where) must equal the original on recorded videos; intermediate edge maps may differ. If verdicts
differ, the `opencv` crate is enabled behind a cargo feature.

## ADR-017: Vietnamese word segmentation from pyvi's model
Status: accepted (2026-12-04)
Context: pyvi's `pyvi3.pkl` holds a `sklearn_crfsuite` CRF whose embedded model is a plain CRFsuite
file.
Decision: Extract the CRFsuite model and `words.txt` once, commit them with pyvi's MIT notice, read
them with `crfs` 0.4.1 (MIT, pure Rust) and port pyvi's feature code.

## ADR-018: Redirects stay inside the allowlist
Status: accepted (2026-12-04)
Context: The Python client followed redirects to any host (fixed, project ADR 0016).
Decision: The Rust client is reqwest 0.13 (rustls) behind a wrapper with the allowlist, a redirect
policy that checks every hop, a per-read timeout and a hard deadline of twice the timeout.

## ADR-019: The generated fallback is temporary tooling
Status: accepted (2026-12-04)
Context: `rust-anything app front-door` scaffolds `rust/app`. Its `src/original.rs` (574 lines)
starts the Python app and proxies every route no unit answers; it stops the process with `expect`
and `panic!` when the original cannot start. On Windows the scaffold first ran `vicecut`, which
resolved to the front door's own `vicecut.exe` and started itself again and again.
Decision: The original is run as `python -m vicecut serve --demo --replayable --port {port}`, so its
name never collides with the Rust binary. `original.rs` is exempt from the module-size and no-panic
rules of ADR-006: it is test tooling, a failure to start the original is fatal by design, and the
file is deleted at the lift (ADR-009). Everything else in `rust/` follows ADR-006, and `rust/app`
still passes `cargo fmt --check` and `cargo clippy -- -D warnings`.
Consequences: The proxy is not shipped in a release. Cookie `expires=` values written by the web
framework from the wall clock are normalized in the recording (`cookie-expires`).

## ADR-020: How a ported layer is proved
Status: accepted (2026-12-04); the time crate is superseded by ADR-021
Context: `rust-anything bridge` proves one unit through PyO3 bindings, but it refuses every export
that must stay in Python, and every `@dataclass` class is one: `bridge` on `domain/cadence.py`
answers "CadencePolicy (class: decorated with `@dataclass`...) must stay in Python". Nearly the whole
domain is dataclasses. The whole-app guide covers this case: record the app instead.
Decision: A module is proved twice. (1) Its Python tests are translated into Rust tests, written
before the code, in the matching crate of ADR-006 (`vicecut-domain`, `vicecut-application`,
`vicecut-adapters`). (2) Once a route only needs ported code, it is routed in `rust/app/src/ported.rs`
ahead of the proxy, and `app replay` must stay at 100 % while the fallback rate goes down. The kill
switch is `RUST_ANYTHING_UNIT_WEB=original`. Times use `chrono` (UTC `DateTime` and `TimeDelta`,
like Python's aware `datetime` and `timedelta`). A value the Python settings already refuse may be
refused by the Rust type instead (e.g. `NonZeroU32` for `publishing.max_per_day`, 1 to 50).
Pure functions and value objects are also pinned by fixtures that `rust/tools/record_fixtures.py`
records from the Python code on hard inputs (Vietnamese text, look-alike Unicode, edge numbers);
CI fails when a fixture no longer matches the Python code.
Consequences: `app wire` is not used, since it needs a crate made by `bridge`; `units.rs` stays as
generated. CI (`.github/workflows/rust.yml`) runs fmt, clippy, tests on three systems,
cargo-deny, and the replay through the front door.

## ADR-021: Times with jiff, not chrono
Status: accepted (2026-12-04)
Context: cargo-deny failed the first Rust CI run on RUSTSEC-2026-0543: "The chrono crate is
unmaintained; all versions are affected", recommending `jiff`. `jiff` 1.1.0 (MIT OR Unlicense,
released 2026-12-02) is maintained.
Decision: Times are `jiff::Timestamp` (Python's aware UTC `datetime`) and `jiff::SignedDuration`
(Python's `timedelta`; a day is exactly 24 hours, as `timedelta(days=1)` is). `chrono` is not used.
Consequences: The licence policy in `rust/deny.toml` lists only licences the dependencies use.

## ADR-022: The recording runs the same on every machine
Status: accepted (2026-12-04)
Context: The first replay on Linux CI passed 135 of 408 cases. Without `web/dist`, FastAPI mounts
no web UI, so unknown paths get its default `{"detail": "Not Found"}` instead of ViceCut's problem
answer (about 270 cases); without ffmpeg, `settings/render:preview` fails, and with another ffmpeg
build its PNG bytes differ.
Decision: `serve --demo --replayable` also answers render previews with a fixed picture (stored
deflate blocks, so not even the zlib version matters); ffmpeg's command lines are checked as their
own cases (ADR-013). The replay job builds `web/dist` from source before replaying, as the
recording does.
Consequences: Before recording again, build `web/` from the committed source.

## ADR-023: Python's text rules, copied on every code point
Status: accepted (2026-12-05)
Context: Answers depend on Python's text rules: `str.strip()` and `str.split()` also cut at
U+001C to U+001F, `re`'s `\w` counts `½` but not combining marks (the `regex` crate does the
opposite), `re` has look-ahead and `regex` has not, and error messages quote values with `!r`, so
the API returns Python's `repr` of strings and floats (`"it's"` in double quotes, `'\x1c'`, `1e-05`).
Decision: One public module, `vicecut_domain::python_text`, holds these rules (`py_isspace`,
`py_strip`, `py_is_word`, `py_isprintable`, `py_repr`, `py_float_repr`). The character classes use
the general category from `unicode-general-category` (Apache-2.0, no dependencies, no `unsafe`).
`tests/fixtures/python_text.json` records Python's answer for every code point and `repr` for
strings and 530 floats (500 random bit patterns); the tests compare all of them. Patterns that
need Python's `\w` or look-ahead are written as code, pinned by fixtures.
Consequences: The crate is on Unicode 16.0, Python 3.12 on 15.0, so the test skips the code points
15.0 leaves unassigned; on them Rust may treat a new letter as a letter where Python does not. The
fixtures are recorded with Python 3.12, the version CI and the release image use; moving to
another Python means recording again.

## ADR-024: Python's float arithmetic, bit for bit
Status: accepted (2026-12-05)
Context: Retry delays and clip scores are floats that end up in schedules and in the API. Python's
`float ** int` is C's `pow`, `math.log(x, b)` is `log(x) / log(b)`, `min(a, b)` keeps `a` unless
`b < a` (so NaN handling depends on the order), and `timedelta(seconds=x)` rounds to the
microsecond, half to even. Rust's `powi` is not `pow`: its result changes with the optimisation
level and the platform (a constant exponent in a release build gives other last bits).
Decision: Ports call `powf`, `ln` / `ln` and the comparison Python makes, and keep Python's
checks as written even where a NaN slips through. Fixtures store floats as their 64-bit pattern,
and tests compare bits, not a tolerance (ADR-003's tolerance stays for values computed through
library maths that may differ by an ulp). Where Python crashes with `ValueError` or
`OverflowError` on input it let through, Rust returns a `DomainError` instead, said in the doc
comment and pinned by a fixture case.
Consequences: Replacing `powf` with `powi` is not caught by the fixtures on every machine (it
gives the same bits for a run-time exponent here); review keeps it out.
serde_json parses floats with its `float_roundtrip` feature: without it, a decimal from the
fixture may land one ulp off (`380 / 1920` did), and a bit-for-bit test would blame the port.

## ADR-025: No cutover: Python and Rust are both kept
Status: accepted (2026-12-05); supersedes ADR-009's switch
Context: The owner decided that the Rust port does not replace the Python app: both stay and both
are released (docs/adr/0017-python-and-rust-side-by-side.md).
Decision: The Python app moves from the repository root to `python/`, next to `rust/` and `web/`.
Parity stays the goal of the port, and the recorded app cases and domain fixtures become a
permanent contract that CI checks on every change. Python stays paused (bug and security fixes)
until Rust reaches parity; then every feature lands in both. Release adds a Rust binary on the
GitHub Release and a Docker tag per backend.
Consequences: Paths in this folder that point at the Python code now start with `python/`
(`python/src/vicecut`, `python/tests`). `tools/record_fixtures.py` runs against the editable
install from `python/`, and `tools/ruff.toml` extends `python/pyproject.toml`. ADR-019's lift
still removes the proxy from release builds; the Python app it pointed at is not retired. A
schema change is a migration both sides apply, for good (ADR-004).

## ADR-026: Python's `sum` and `dict`, kept
Status: accepted (2026-12-05)
Context: Job progress sums stage weights with `sum()`, which Python 3.12 computes with Neumaier's
compensation (`sum([1e100, 1.0, -1e100])` is `1.0`, `sum([0.1] * 10)` is `1.0`); a plain Rust
fold gives other last bits. Stage metrics and storage parts are `dict`s: insertion order is the
order they are stored and sent in, a repeated key keeps its first place and its last value, and
two dicts are equal whatever their order. Python also prints an `int` passed where a float is
expected (`TimeWindow(10, 5)`, `humor_score=11`) without the `.0`.
Decision: `python_math::py_sum` is CPython 3.12's float `sum` (start at the int 0, compensate,
drop a compensation that is not finite); fixtures compare it to the bit on 400 random lists.
Dicts become a `Vec` of pairs with the dict rules, and `Metrics` compares without order. Rust
carries floats where Python accepted both, so its messages always print the `.0`; integer
weights sum to the same value either way.
Consequences: Fixtures pass floats where the message prints a number. A NaN that `inf - inf`
creates has the hardware's sign (x86 sets it, ARM does not), so tests accept any NaN for a
NaN; every other float is compared to the bit. When Python changes its
`sum` again, the fixture check in CI fails and this ADR is revisited.
