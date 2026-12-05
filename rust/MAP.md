# Rust port: map

The plan and the claims. Measured state comes from `rust-anything status`; this file says what is
planned, who works on it, and where to read more.

- Decisions: [DECISIONS.md](DECISIONS.md) (ADR-001 to ADR-024)
- Terms: [GLOSSARY.md](GLOSSARY.md)
- Research: [research/](research/) (one file per heavy dependency)
- Hand-off between sessions: `HANDOFF.md` (written at each checkpoint)

## Stage

| Step | State |
| --- | --- |
| 1. Decisions (rounds 1-2) | done |
| 2. Research of heavy dependencies | done (claims re-checked against code and crates.io) |
| 3. Record the app (`app record --http` on `vicecut serve --demo --replayable`), `app replay` 100 % | 408/408; jobs, SSE and media still to record |
| 4. Front door (`app front-door`) | done: 408/408, fallback 100 % |
| 5. Units by wave | in progress: fallback 99.8 % (407/408) |
| 6. Lift and shadow (ADR-009); no cutover, both kept (ADR-025) | open |

## Units

95 units in 14 waves (from `rust-anything analyze . --whole-app`). States: `open`, `claimed`,
`ported`, `wired`, `lifted`.

| Wave | Units | Lines | Checkpoint | State |
| ---: | --- | ---: | --- | --- |
| 0 | `domain/{cadence,errors,eta,language,settings_schema,topics}`, `application/queries/`, `application/use_cases/job_pools` | 370 | A (waves 0-3) | `domain/{cadence,errors,eta,language,settings_schema,topics}` ported; `application/queries`, `use_cases/job_pools` wait for the application crate |
| 1 | `domain/{accounts,clip_appeal,clip_budget,engine,health,hooks,models,passwords,progress,retry,scanned_videos,screen,settings_validation,signals,storage_policy}`, `adapters/` (root) | 1,160 | A | `domain/{accounts,clip_appeal,clip_budget,engine,health,passwords,retry,scanned_videos,screen,settings_validation,signals}` ported, with Python's text rules (`python_text`, ADR-023) and number rules (`python_math`, ADR-024); `hooks`, `models`, `progress`, `storage_policy`, `adapters/` open |
| 2 | `domain/{clip_trim,clips,comment_signals,found_videos,heatmap,hook_policy,jobs,loudness,post_text,profanity,progress_codec,region_model,spike,subtitles,transcript_lines,video}`, `application/ports/{auth,health,screen}` | 1,560 | A | open |
| 3 | `domain/{audience_evidence,clip_publishing,hook_heuristics,region_merge,scoring,settings_videos,speech_moments}`, `application/ports/videos` | 410 | A | open |
| 4 | `domain/{regions,settings_fields}`, `application/ports/moments` | 614 | B | open |
| 5 | `domain/settings_sections` | 207 | C | open |
| 6 | `domain/{app_settings,hardware}` | 248 | D | open |
| 7 | `domain/{channels,settings_codec}`, `application/ports/settings` | 305 | E | open |
| 8 | `application/` core (tangled: ports, studio, use_cases/jobs), `domain/settings_changes` | 3,908 | F | open |
| 9 | `adapters/{events,secrets,storage/sqlite}`, `application/use_cases/{accounts,auth,channels,clips,engine,health,job_handlers,publications,secrets,suggestions}` | 2,044 | G | open |
| 10 | `adapters/{auth,storage,tiktok}`, `adapters/{media,youtube}` (tangled), `application/use_cases/{settings,settings_tools}` | 4,017 | H | open |
| 11 | `adapters/{health,llm}`, `adapters/web` + routers (tangled) | 2,736 | I | open |
| 12 | `bootstrap/` + factories (tangled) | 3,481 | J | open |
| 13 | `scripts/` | 845 | - | kept in Python (ADR-001) |

## Routes answered by Rust

| Route | Crate | Since |
| --- | --- | --- |
| `GET /api/v1/healthz` (with the security headers layer) | `vicecut-adapters::web` | wave 0 |
