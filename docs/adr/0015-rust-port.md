# ADR 0015: ViceCut is ported to Rust in the same repository

- Date: 2026-12-04
- Status: accepted (decision of the project owner)

## Context

The owner wants a Rust version of ViceCut with every feature of the Python app and every screen of
the Studio UI working, built in this repository so both versions stay visible side by side. The
Python app is about 26,000 lines in four Hexagonal layers, with 77 API operations, 15 CLI commands,
951 unit tests and 50 end-to-end tests.

## Decision

- The port lives in `rust/`, a cargo workspace whose crates mirror the layers: `vicecut-domain`,
  `vicecut-application`, `vicecut-adapters`, `vicecut-bootstrap` (the `vicecut` binary). Crate
  dependencies enforce the same direction as import-linter does for Python.
- The port is driven by [rust-anything](https://github.com/erkamyaman/rust-anything): the Python app
  is recorded over HTTP, an axum front door proxies routes not yet ported to it, each unit is proved
  against recorded cases before it is wired in.
- The decisions of the port (scope, equivalence bar, data compatibility, stack, targets, cutover) are
  in [rust/DECISIONS.md](../../rust/DECISIONS.md). Among them: the web UI and `openapi.json` do not
  change, and the Rust binary reads and writes the same `config.toml`, database and secret vault.
- Until the Rust app reaches full parity, the Python app is in maintenance: security and bug fixes
  only. At full parity, v0.2.0 ships with Rust as the main app.

## Consequences

- CI gains a Rust job (fmt, clippy, test, cargo-deny) on Windows, Linux and macOS.
- The clean-code rules gain a Rust section in [development.md](../development.md).
- A schema migration has to be applied by both apps until the Python app is retired.
