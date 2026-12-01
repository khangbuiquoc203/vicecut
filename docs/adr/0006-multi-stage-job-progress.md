# ADR 0006: Multi-stage job progress

- Status: accepted
- Context: a job used to report one number and one sentence ("Downloading chat replay and finding
  moments"), set once. A scan of a long VOD takes ten minutes or more, so the Jobs page gave no way to tell
  a running job from a stuck one: which video section is downloading, how many MB, at what speed, which
  clip out of how many, how long is left.

## Decision

- **The model is a value object in the domain** (`domain/progress.py`): `JobProgress` holds
  `StageProgress` entries (status `pending | running | done | skipped | failed`, `weight`, `fraction`, a
  `detail` sentence, `items_done / items_total`, numeric `metrics`) plus a list of `ItemProgress` rows (one
  per candidate moment) and the ETA. Everything is immutable; time is passed in, never read.
- **`overall` is derived, never stored by callers:** the weighted mean of the stage fractions, skipped
  stages excluded (their weight is shared out again). A stage's fraction never goes backwards, so `overall`
  never does either (property-tested).
- **Each kind of job declares its stages** (`JobHandler.stages`). A scan has Metadata, Chat replay,
  Detecting moments, Downloading, Transcribing, AI rating, Rendering. Handlers that only had a fraction keep
  calling `progress(fraction, step)`, which drives their single stage.
- **Reporting goes through an ambient `ProgressSink`** (`application/progress.py`, a `ContextVar` installed
  by the job runner for the duration of a job; a no-op elsewhere). The alternative, a progress argument on
  every port (footage, transcriber, judge, renderer), would change all of them for a cross-cutting
  concern, and the live engine would pass `None` everywhere. The cost is that the dependency is implicit:
  adapters call `current_progress()`, and tests install a recording sink with `use_progress`.
  Domain code never touches it. Hexagonal layers are unchanged (`lint-imports` enforces them).
- **Adapters translate their source** into sink calls and the domain knows nothing about them: yt-dlp
  `progress_hooks` (bytes, speed, fragments), chat replay (messages read, offset against the video length),
  ffmpeg `-progress pipe:1` (`out_time_us` against the output length, `speed=`), faster-whisper
  (`segment.end` against `info.duration`). The LLM calls cannot be split up: the stage says "Asking the AI to
  rate the moment (clip 2/5)" and `overall` stays right through the weights.
- **Clip by clip, the four per-clip stages take turns** (download clip 1, transcribe clip 1, rate, render,
  then clip 2…). So one stage is *current*, and the others that have started stay `running` with only an
  item count. `items_total` is the number of clips aimed for and grows if rejected moments force more
  attempts; a finished stage's total is what it actually handled.
- **ETA** (`domain/eta.py`, `application/progress_tracker.py`): an exponentially weighted moving average
  (alpha 0.3) of the progress speed. Current stage by its own speed, the stages still to come by the
  seconds one unit of weight has cost so far (or, before any stage is done, by extrapolating the current
  one). Stages that take turns clip by clip use the job's overall speed instead. With fewer than 3 samples
  or less than 5 s of history the answer is `None` and the UI says "Estimating…".
- **Throttle and persistence.** `ThrottledProgressReporter` lets at most two updates a second through per
  job; a stage change, an item change or the end is always forced. Each published snapshot is saved in
  `jobs.progress_json` (migration 0006), so a reload shows the real state. On start-up a job that was
  running becomes `failed("interrupted")` and its current stage is marked failed with the same message.
- **Job log.** A short event log per job (`job_events`, the newest 200 lines), served by
  `GET /jobs/{id}/events` and pushed as the `job.log` SSE event. The `job.progress` event carries the whole
  `JobProgress`.
- **Cancel** is checked at every progress tick (it raises inside the handler), so a download or render
  stops within moments, not at the next step.

## Consequences

- A new kind of job needs its stage list and a few sink calls; nothing else changes.
- The ETA is rough when stage durations differ a lot from their weights (rendering time depends on the
  clip, download time on the network); the weights are tuned by hand from a real scan.
- Progress numbers cross three boundaries (sink, JSON column, OpenAPI). `domain/progress_codec.py` and the
  OpenAPI schema are the two places that list every field.
- The sink is global to the call chain, so work started on another thread inside a job does not report
  unless the context is copied. Nothing in the pipeline does that today.
