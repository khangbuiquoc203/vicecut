# ADR 0012: Reading the streamer's speech when a video has no chat

- Status: accepted (2026-11-29)
- Context: uploads (a streamer's GTA VI episodes) have no chat replay. Comments rarely name a time, and
  YouTube often has no "Most replayed" curve, so loudness was the only signal left. Loudness is the
  weakest one (ADR 0007): on a 4.4-hour video it found 17 regions for the 22 clips asked for
  (ADR 0011). The owner asked for the streamer's speech to be read instead.

## Decision

- **A fifth moment source, `speech`** (`application.speech_source`, Strategy like the others). It runs
  only for videos that are **not live replays**. A live replay keeps its chat, which is faster and
  measured to work. It is a background source next to the loudness and the chat.
- **The whole video is transcribed in one fast pass** (`WhisperSpeechSkimmer`):
  - only the audio track is downloaded;
  - `moments.speech_model` (default `large-v3-turbo`) runs in faster-whisper's batched pipeline with
    greedy decoding, keeping the usual noise and hallucination filters;
  - the model is freed afterwards, so the language model that reads next and the full models of the
    kept clips have the GPU.
  - Measured on a 20-minute upload: 24 s, download included (about 50× real time). A 4-hour video
    takes about 5 min.
- **The language model reads it four minutes at a time** (`LlmSpeechJudge`, about 2-3 thousand tokens
  a chunk, inside a 4k context).
  - Each line is shown as `#n [h:mm:ss] text`. The model answers with line numbers and a score of 0-10,
    at most 4 per chunk. Models copy an index more reliably than they copy a time.
  - Picks under 5 are dropped. Each pick becomes a peak at the start of its line, with strength
    score/10 and weight `moments.weight_speech` (0.9). From there regions are built as usual.
  - The speech is untrusted: it is sent as JSON data, the answer must match a strict schema, and it
    can only name lines of its own chunk. A chunk the model fails on is left out, with a note.
  - Measured on the same upload: 5 chunks in 98 s, the model's first load included. The picks were
    the streamer's reactions ("Không cho á?", "trời Chết thắng", "Bảo đây Ủa").
- Settings: `moments.use_speech` (on), `moments.weight_speech`, `moments.speech_model`. A new job
  stage, `speech` ("Reading the speech"), comes after the loudness. The audio download is shared code
  (`adapters.youtube.audio_track`). The loudness and the speech each download the audio, at the same
  time.

## Consequences

- A 4-hour upload takes about 5 min for the transcription plus about 1 min of the language model per
  20 min of video, before any region is downloaded.
- The speech source needs the language model (`ai.judge_provider = llm`) and transcription switched
  on; otherwise it is skipped with a note.
- The audio track is downloaded twice (about 120 MB for 4 hours). Sharing one file between the two
  sources would need a per-scan cache; that is not worth it yet.
- Recognition mistakes reach the model. The picks are a starting point: the judge and the picture
  check still rate every region before it is kept.
