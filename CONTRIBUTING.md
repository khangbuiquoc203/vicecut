# Contributing to ViceCut

Thanks for helping. ViceCut is for the Vietnamese market: it finds GTA 6 moments from Vietnamese
streamers and YouTubers, renders 9:16 clips with Vietnamese subtitles, and can post them to TikTok.
Everything below is short on purpose; the details are in
[docs/development.md](docs/development.md).

Please read first:

1. [docs/development.md](docs/development.md): the engineering rules, the commands CI runs, how to add a platform.
2. [docs/architecture.md](docs/architecture.md): how the code is organised.
3. [docs/adr/](docs/adr/): why things are the way they are. Departing from a decision needs a new ADR.
4. [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md) and [DISCLAIMER.md](DISCLAIMER.md).

## Language

- **The web UI is English** ([ADR 0003](docs/adr/0003-english-ui.md)): every visible string lives in
  `web/src/shared/i18n/en.json`.
- **Everything the audience sees stays Vietnamese**: hooks, subtitles, captions, hashtags, hype words, search
  queries and caption templates. Do not translate them.
- Code, comments, commit messages and docs are English.

## Set up and check

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e "./python[dev]"
cd web && npm ci && npx playwright install chromium && cd ..
vicecut serve --demo                                    # http://127.0.0.1:8080, simulated data
cd web && npm run dev                                   # Vite on :5173, proxies /api to :8080
```

Before opening a pull request, everything CI runs must be green:

```bash
(cd python && ruff check . && ruff format --check . && mypy && lint-imports && pytest)
(cd rust && cargo fmt --all --check && cargo clippy --workspace --all-targets && cargo test --workspace)
cd web && npm run typecheck && npm run lint && npm run depcruise && npm run test:coverage && npm run build
cd web && npm run build-storybook && npm run test:e2e      # needs `vicecut` on PATH (or VICECUT_BIN)
```

- **Tests first** for domain, application and feature hooks. Unit tests do not touch the network, sleep, or
  read the real clock.
- **Changing the API?** Edit the Pydantic schema, then `vicecut openapi` and `cd web && npm run gen:api`.
- **New UI?** It needs a Storybook story (light and dark, every state) and no serious accessibility violation
  (`npm run test:e2e` runs axe on every page and story).
- **Changing a setting or adding one?** `python python/scripts/generate_config_docs.py` regenerates
  `docs/configuration.md`.
- **Adding a dependency?** `python python/scripts/third_party_notices.py` regenerates `THIRD_PARTY_NOTICES.md`; GPL and
  AGPL dependencies are not accepted.
- **Hooks:** `pip install pre-commit && pre-commit install` runs gitleaks and ruff before each commit.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:` ...) and
  stay small.

## Adding a new live platform

Write adapters for the `LiveFinder`, `LiveChatSource` and `Recorder` ports (and the VOD ports if you want
`scan-vod`), wire them in `bootstrap/factories/`, and test them with fakes. See "Adding a platform" in
[docs/development.md](docs/development.md).

## What we will not merge

- **Anything that evades protections:** captcha or bot-check bypass, browser-fingerprint spoofing, residential
  proxy rotation to dodge rate limits, credential scraping. This is a firm rule, whatever the reason.
- Telemetry, analytics, or any paid service switched on by default.
- Secrets or personal data in the repository, or an API that returns a stored secret.
- Real streamers' names, avatars or footage in tests, docs or screenshots. Demo mode (`--demo`) uses invented
  data; use it for screenshots.
- Features whose main purpose is to repost content against its owner's wishes.
- Requests for the maintainer to run ViceCut against a real channel or to publish clips. The project ships source code for study. The person who runs it is responsible for the footage.

## Reporting problems

Bugs and ideas: open an issue (templates provided). Security problems: privately, see
[SECURITY.md](SECURITY.md). Remove tokens and anything private from logs before pasting them.
