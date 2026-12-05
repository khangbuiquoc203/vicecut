# Architecture

ViceCut finds GTA 6 (GTA VI) moments from Vietnamese streamers and YouTubers, renders 9:16 clips with Vietnamese
subtitles, and (optionally) posts them to TikTok. This page describes how the code is organised **as it is
today**. The reasons behind the main decisions are in [docs/adr/](adr/).

## The pipeline

```
             ┌──────────── LiveStreamCollector ────────────┐
 followed  ──► YtDlpLiveFinder           YtDlpLiveDiscovery ◄── YouTube "Live" search (Vietnamese)
 channels    └──────────────────────┬──────────────────────┘      └─► Discover page (suggestions)
                                    ▼  (each new live stream)
 LiveSupervisor ──► LiveSession (one thread per stream)  ──► LiveBoard (what the Live page shows)
                     ├─ SegmentRecorder: ffmpeg records HLS into a ring buffer (10 s segments)
                     └─ ChatDownloaderLiveChat ──► MomentDetector
                                                    ├─ ChatSpikeDetector (chat speed vs the channel's baseline)
                                                    └─ score_chat (Vietnamese "hype" words, super chats)
                                    ▼ MomentCandidate
 ClipPipeline: FootageRouter (ring buffer | yt-dlp VOD section)
               → subtitles (Whisper → AI edit → profanity masking)
               → Judge (score + caption: LLM, falls back to a chat-based heuristic)
               → [only clips above the threshold] HookWriter (two-step LLM, HookPolicy, fallback)
               → FfmpegClipRenderer (9:16 layout, word-by-word subtitles, hook, loudness)
                                    ▼ ProducedClip  (review in Studio: approve, edit, reject)
 PublishService: least-loaded account → CadencePolicy → Publisher
                 (browser | official API | dry run), each account's credentials checked first
```

`scan-vod` uses the same detector and pipeline, with the chat replay and a downloaded section of the video
instead of the live stream and the ring buffer.

## Backend: hexagonal layers

`domain ← application ← adapters ← bootstrap`, enforced by import-linter in CI.

| Layer | Folder | May depend on | Holds |
|---|---|---|---|
| Domain | `python/src/vicecut/domain` | standard library only | models, spike and scoring maths, cadence, caption rules, settings schema and validation, channel/clip/job/account state machines, health results. No I/O, no clock, no logging. |
| Application | `python/src/vicecut/application` | domain | use cases (`detect`, `produce`, `publish`, `live`, `vod`, `use_cases/*`) and the ports (`Protocol`s) they need. |
| Adapters | `python/src/vicecut/adapters` | application, domain | yt-dlp, chat-downloader, ffmpeg, OpenCV, faster-whisper, LLM, TikTok, SQLite, secrets vault, health checks, and the FastAPI web adapter. |
| Bootstrap | `python/src/vicecut/bootstrap` | everything | config, the composition root (`container.py`, `factories/`), CLI, `serve`. The only place adapters are constructed. |

External failures are translated to `ExternalServiceError` (or a subclass) at the adapter. The web adapter
maps errors to RFC 9457 `application/problem+json`.

### Composition root

`bootstrap/container.py` wires the object graph; adapters come from factories in `bootstrap/factories/`.
`RealStudioAdapters` builds the real ones, `DemoStudioAdapters` builds simulated ones (`vicecut serve --demo`),
so the UI, the end-to-end tests and the screenshots never touch YouTube, Ollama or TikTok
([ADR 0002](adr/0002-composition-root-factories.md)).

### Studio (the web UI's backend)

`adapters/web/` is a driving adapter: a route parses the request, calls a use case or query, maps the result
to a DTO. There is no business logic in routes.

- **API contract first.** Pydantic schemas produce `web/openapi.json` (`vicecut openapi`); the frontend's
  TypeScript types are generated from it (`npm run gen:api`). CI fails when they drift.
- **Settings live in the database** with a schema table as the single source of truth for validation, the API
  and the form; each field says whether a change applies immediately, to new sessions, or after an engine
  restart. The engine reads settings through a `SettingsProvider`, so most changes apply while it runs
  ([ADR 0004](adr/0004-settings-in-db.md)).
- **Secrets** go to an encrypted vault, are write-only through the API, and environment variables win.
- **Jobs** (`scan_vod`, `rehook_clip`, `health_check`, `pull_model`, `download_whisper`) run on a worker with
  progress; events reach the browser through Server-Sent Events.
- **Engine control** is a state machine (`EngineController`) running the engine on threads in the same process.
- **Health and setup:** a `HealthRegistry` (Composite) runs the system checks; wizard progress and the
  hardware-based model recommendation live on the server.
- **Authentication:** optional password, session cookie, CSRF token, login rate limit
  ([ADR 0005](adr/0005-studio-authentication.md)).
- **Job progress** is multi-stage: weighted stages, items, metrics, an ETA, a per-job log; adapters report
  through an ambient `ProgressSink` ([ADR 0006](adr/0006-multi-stage-job-progress.md)).

## Frontend: Feature-Sliced

`web/src`: `app → pages → widgets → features → entities → shared`. A layer imports only from layers below it,
slices on the same layer do not import each other, and everything is imported through a slice's `index.ts`
(dependency-cruiser enforces this).

- **Server state** lives only in TanStack Query (query-key factories per entity); the realtime events invalidate
  queries.
- **Design system**: tokens in `shared/ui/tokens.css` mapped into Tailwind; Storybook shows every component and
  state in light and dark; Playwright runs axe over every page and story.
- **All visible text** is in `shared/i18n/en.json` ([ADR 0003](adr/0003-english-ui.md)). Clip content (hooks,
  subtitles, captions, hashtags) stays Vietnamese.

## Where patterns are used

| Pattern | Where |
|---|---|
| Ports & Adapters | `application/ports/*` ↔ `adapters/*` |
| Abstract Factory | `RealStudioAdapters` / `DemoStudioAdapters` |
| Strategy | 9:16 layouts, publishers (browser / official / dry run), judges, sensitivity presets |
| Composite | `HealthRegistry`; `FallbackJudge(LLM, Heuristic)` and `FallbackHookWriter` ([ADR 0001](adr/0001-hook-writer.md)) |
| State | `EngineController`, clip / job / channel status machines |
| Command + Registry | `JobHandler` + `JobRegistry` |
| Observer | `InMemoryEventBus` → SSE → the frontend's query cache |
| Decorator | `SuggestingDiscovery` over `LiveDiscovery`; `CookieExtractor` over the yt-dlp extractor |
| Null Object | `NullNotifier`, `NullTranscriber`, `NoWebcamFinder`, `NoSceneCheck`, `DryRunPublisher` |
| Router | `FootageRouter` (live → ring buffer, VOD → yt-dlp), `PublisherRouter` (by mode) |
| Repository | SQLite repositories per aggregate |
| Token bucket | `CadencePolicy` |

## Safety

- Outgoing HTTP goes through `UrllibHttpClient` with a host allowlist; subprocesses always get an argument list
  and a timeout.
- Chat, titles and transcripts are untrusted: they reach the LLM as JSON in a DATA block, answers must match a
  schema, and captions are stripped of links and @mentions again before posting.
- Safe defaults: dry run, held clips from auto-discovered channels, bind to `127.0.0.1`, password required to
  listen elsewhere. No captcha, bot-check or fingerprint evasion, ever.
- No telemetry.
