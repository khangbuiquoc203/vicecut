# ADR 0004: Settings stored in the database, and when they apply

- Status: accepted (2026-11-22)

## Context

The owner wants to tune sensitivity, AI, rendering, publishing, discovery, the live engine and
notifications from the web UI, taking effect as soon as possible, without opening `config.toml`. The
engine used to build every part once from the config (`cached_property`), so any change needed a restart.

## Decision

1. **What goes where.**
   - The sections `detection` (spikes and scoring), `ai` (transcription, judge, hook, subtitles),
     `render`, `publishing` (except the account list), `discovery`, `live` and `notifications` are stored
     in the `settings` table (one JSON row plus a `version`) and in `settings_history` (the last 50
     versions, migration 0003).
   - These stay in `config.toml`, read-only on the web:
     - `data_dir`, the bind address (host/port), `log_level`, the list of TikTok accounts;
     - the names of the environment variables that hold secrets;
     - the non-secret `tiktok_browser.*` and `tiktok_official.*` entries;
     - `discovery.blocked_channel_ids` (replaced by the Block button on the Streamers page);
     - `render.fonts_dir`, `hook.prompt_dir`, `transcribe.separator_model`;
     - `watchlist` (imported into the Streamers page).
2. **First import.**
   - When the database has no settings, they are created from `config.toml` (idempotent). A value outside
     the new limits falls back to its default and is logged, so an old file never stops the app.
   - From then on the database is the source of truth. Differences with the file are logged once at
     start-up and returned as `ignored_config_paths`, so the UI can show a banner.
   - The CLI (`vicecut run`…) still reads its settings from `config.toml` (static).
3. **One schema.** `domain/settings_fields.py` declares each field: type, min/max/step, unit, choices,
   apply level, `advanced`, and its help text. Validation (every error with its path), cross-field
   rules, `/settings/schema` and the web form all come from this table. The sensitivity preset is
   *derived* from the values: when they match a preset table it is that preset, otherwise `custom`, so it
   is never stored and cannot drift.
4. **Apply levels.** `IMMEDIATE` (the next clip, tick or post), `NEW_SESSIONS` (spike thresholds: each live
   session keeps its own `ChatSpikeDetector`), `ENGINE_RESTART` (`live.segment_s`, `live.retention_s`,
   `live.latency_s`: the ring-buffer recorder).
5. **Hot apply (a new pattern: a proxy rebuilt per settings version,
   `application/settings_runtime.Rebuilt`).**
   - The engine receives a `SettingsProvider` (an immutable snapshot; `SettingsService` swaps the
     `SettingsHolder` atomically after each save).
   - A part that depends on settings is rebuilt when *its* part of the settings changes (keyed by section
     or field) and is fetched at the moment it is used:
     - `ClipPipeline`: producer and rehook by `(ai, render)`; Whisper reloads only when the transcription
       part changes, lazily and behind a lock;
     - `SettingsDiscovery`, `SettingsNotifier`, `PublisherRouter` (picks the publisher per post by mode);
     - `PublishService` reads the cadence, caption template and hashtags on every enqueue and publish;
     - the supervisor reads `max_sessions`, the runner reads its interval every round;
     - `MomentDetector` reads the spike settings when a session starts, the scoring per candidate.
   - Chosen over changing every adapter to take a provider: the adapters stay as they are and the wiring
     lives in `bootstrap/factories/` (ADR 0002). `container.py` lost its pipeline, publishing and
     recording parts.
6. **Secrets.**
   - `SecretVault` uses Fernet: the key in `data/secret.key`, the values in `data/secrets.json`; chmod 600
     on POSIX, `icacls` granting only the current user on Windows (best effort).
   - Environment variables win over the vault. The API is write-only.
   - Outgoing HTTP errors log only the scheme and host, since a Telegram URL contains the token.
7. **Optimistic locking.** `GET /settings` returns an `ETag`. `PATCH` requires `If-Match`: missing → 428,
   stale → 412, invalid → 422 with `errors[].path`.

## Consequences

- Most settings change from the web without a restart; the fields that need one are marked in the UI.
- Per-channel overrides (`ChannelOverrides`) can be added later as another provider behind the same
  interface.
- The frame preview runs synchronously (30 s timeout); it does not move to a job when it takes longer
  than 3 s.
