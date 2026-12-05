# ADR 0017: Python and Rust live side by side

- Date: 2026-12-05
- Status: accepted (decision of the project owner); amends [ADR 0015](0015-rust-port.md)

## Context

ADR 0015 planned a cutover: once the Rust port reached full parity, v0.2.0 would ship with Rust as
the main app and the Python app would be retired. The owner has since decided that neither version
replaces the other. Both stay in the repository and both are released. With the Python package at
the repository root and the port in `rust/`, the layout also suggested that one of them was the
real app and the other a guest.

## Decision

- **Layout.** Three folders at the root, one per part:
  - `python/` holds the Python backend: `src/vicecut`, `tests`, `pyproject.toml` and the
    maintainer scripts (`python/scripts`).
  - `rust/` holds the Rust backend, a cargo workspace (ADR 0015).
  - `web/` holds the Studio UI that both backends serve.

  Shared material stays at the root: docs, assets, the Dockerfile, the changelog and the licence.
- **Parity.** Every feature goes into both backends. The cases recorded from the Python app over
  HTTP are a permanent contract: CI replays them against the Rust binary and fails when the two
  answer differently. The fixtures recorded from the Python domain work the same way, one level
  lower. `openapi.json` remains the single API contract for both.
- **Release.** Both are released. The Python package goes to PyPI as before, the Rust binary is
  attached to the GitHub Release, and the Docker image gets one tag per backend.
- **Pace.** Until the Rust backend catches up, the Python backend takes bug and security fixes only.
  After that, both are developed together.

## Consequences

- Python commands run from `python/` (`cd python && pytest`), and installing from a checkout is
  `pip install -e ./python`. CI jobs for Python use `working-directory: python`.
- The wheel is built from `python/` and still embeds the web UI (`python/scripts/build_release.py`).
- A schema migration, a new setting or a new API operation is done in both backends, in the same
  pull request or with the Rust half tracked in `rust/MAP.md`.
- The Docker tags and the Rust release job are added when the Rust backend first ships a release.
