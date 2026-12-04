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
Status: accepted (2026-12-04)
Decision: An axum front door serves the routes already ported and proxies the rest to the Python
app; `app shadow` compares the two. The Python app stays the official one until parity is
complete: fallback 0, `obligations --check` empty, the 50 E2E tests green against the Rust binary.
Then v0.2.0 ships with Rust as the main app.
Consequences: Python is paused: maintenance and security fixes only, until cutover.

## ADR-010: Git workflow
Status: accepted (2026-12-04)
Decision: One branch per wave (`rust/wave-N`), merged through a pull request once CI is green.
Small Conventional Commits with the `rust` scope, e.g. `feat(rust): port domain/scoring`.
