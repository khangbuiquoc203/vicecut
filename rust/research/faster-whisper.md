# faster-whisper (speech-to-text)

Researched 2026-12-04. Installed in `.venv`: faster-whisper 1.2.1, ctranslate2 4.9.0, av 15.1.0.

## 1. How ViceCut uses it today

All in `python/src/vicecut/adapters/media/transcriber.py` unless noted.

- Model: `faster_whisper.WhisperModel(model, device=, compute_type=)` (transcriber.py:120-124), loaded
  lazily once per settings key, under a lock; `release()` drops it and runs `gc.collect()` (:110-114).
  - `model`: `ai.whisper_model`, default `"small"` (domain/settings_sections.py:84); secondary models
    `ai.secondary_models` (bootstrap/factories/transcription.py:64); the skim model
    `speech_model = "large-v3-turbo"` (domain/settings_sections.py:185).
  - `device`: `auto | cuda | cpu` (domain/settings_fields.py:98).
  - `compute_type`: `int8 | int8_float16 | float16 | float32`, default `int8` (settings_fields.py:100-102).
- Call (transcriber.py:74-83): `transcribe(str(media), language="vi", beam_size=5, word_timestamps=True,
  vad_filter=True, condition_on_previous_text=False, initial_prompt=<hint + vocabulary or None>)`.
  `vad_parameters` is not passed, so faster-whisper's `VadOptions` defaults apply (Silero VAD v6 ONNX,
  `threshold 0.5`, `min_silence_duration_ms 2000`, `speech_pad_ms 400`, `faster_whisper/vad.py:37-42`).
- Batched mode (transcriber.py:67-72): `BatchedInferencePipeline(model).transcribe(..., batch_size=16)`
  for the whole-video skim, with `beam_size=1` (speech_skim.py:26-30). In batched mode faster-whisper
  forces VAD with `max_speech_duration_s = chunk_length (30 s)` (`faster_whisper/transcribe.py:394-410`).
- Per segment it reads `segment.end` (progress, :128-134), `no_speech_prob`, `avg_logprob`,
  `compression_ratio`, `text` (noise filter, :97-108: drop when `no_speech_prob > 0.6 and
  avg_logprob < -1.0`, or `compression_ratio > 2.4`, or English text in a `vi` run, or a hallucination),
  and `segment.words[].word/start/end` (:92-95). `info.duration` drives progress (:84).
- Model cache/download: `faster_whisper.utils.download_model(model, local_files_only=True)` and
  `download_model(model)` (models.py:11-29). Names map to Hugging Face repos, e.g. `small` ->
  `Systran/faster-whisper-small`, `large-v3-turbo` -> `mobiuslabsgmbh/faster-whisper-large-v3-turbo`
  (`faster_whisper/utils.py:17-30`). Health check `WhisperModelCheck` (adapters/health/services.py:113).
- GPU: CTranslate2 4.x needs `cublas64_12.dll` and `cudnn64_9.dll` (cuda_libraries.py:109); a
  "Library X is not found" error is remembered for the process because CTranslate2 then hangs
  (gpu_fault.py:16-50).
- Decorators (keep in Rust as is): `VocalIsolatingTranscriber` (Demucs/torch, vocals.py, optional
  `quality` extra), `EnsembleTranscriber` (:168-187).
- Audio decoding is done inside faster-whisper with PyAV (`faster_whisper/audio.py:37-63`, 16 kHz mono
  float32 resample); ViceCut never imports `av` itself (see `pyav-ffmpeg.md`).

## 2. Rust options

| Crate | Version / date | Licence | Engine |
|---|---|---|---|
| `ct2rs` (jkawamoto/ctranslate2-rs) | 0.11.4, 2026-12-02 | MIT | CTranslate2 (same engine and same model files as today) |
| `whisper-rs` (codeberg tazz4843) | 0.16.0, 2026-03-12 | Unlicense | whisper.cpp (GGML models) |
| `candle-transformers` (huggingface/candle) | 0.11.1, 2026-10-31 | MIT OR Apache-2.0 | pure Rust; Whisper is an example |
| `ort` (pykeio) | 2.0.0-rc.15, 2026-10-19 (no stable 2.x) | MIT OR Apache-2.0 | ONNX Runtime 1.31 |

**ct2rs** (docs.rs `ct2rs::Whisper`, `WhisperOptions`, `Segment`):
- Builds CTranslate2 from source with CMake + a C++ compiler; `cuda`, `cudnn`, `cuda-dynamic-loading`
  features need `CUDA_TOOLKIT_ROOT_DIR`; `system` links a preinstalled CTranslate2. README lists
  platform feature sets for Linux ARM (`openblas`, `ruy`) and Apple Silicon (`accelerate`, `ruy`), so
  all four targets are plausible; CUDA only on Windows/Linux x64.
- Covers: same CTranslate2 model directories as faster-whisper (no reconversion), `compute_type`,
  device, `beam_size`, `return_no_speech_prob`, `return_scores`, `suppress_blank`, `max_length`,
  `generate_segments()` returning `Segment { start, end, text, words: Option<Vec<Word>> }`.
- Misses (relative to faster-whisper): Silero VAD; `initial_prompt` / `condition_on_previous_text`
  are not visible in the documented API; segment `avg_logprob`, `compression_ratio`, `no_speech_prob`
  are not on `Segment`; the temperature-fallback loop, the batched pipeline and
  `download_model` (there is a `hub` feature) are faster-whisper Python code, not CTranslate2.
- Important: faster-whisper's word timestamps come from CTranslate2's `align()`
  (`faster_whisper/transcribe.py:1698-1709`) plus Python post-processing (`add_word_timestamps`
  :1567, `merge_punctuations` :1910); the temperature fallback is `generate_with_fallback` :1402.
  Parity requires porting that Python on top of whatever `ct2rs` exposes.

**whisper-rs**: features `cuda`, `vulkan`, `metal`, `coreml`, `openblas`; Linux "just works",
Windows/macOS via BUILDING.md. Has `set_token_timestamps`, `set_split_on_word`, `set_initial_prompt`,
`set_no_context`, `set_language`, built-in VAD (`enable_vad`, `set_vad_model_path`). Different
decoder, different models (GGML), different timestamp algorithm: words and times will not match.

**candle**: example supports language forcing and segment timestamps; no word timestamps, no VAD,
no CTranslate2 int8 models. Too much to build.

**ort**: could run Silero VAD (the same `silero_vad_v6.onnx` faster-whisper ships) exactly; running
Whisper itself in ONNX means another model export and decoder. Use only for VAD.

## 3. Recommendation

Two-stage plan:
1. **First (parity-safe): keep faster-whisper behind a Python sidecar.** A tiny `vicecut-stt` helper
   (a new console script in the Python package, so users keep a Python env with faster-whisper; the
   Docker image already has one) run as a subprocess with an
   argument list and a timeout, reading the settings as arguments and printing one JSON line per
   segment (`start, end, text, no_speech_prob, avg_logprob, compression_ratio, words[]`) plus
   `info.duration`. The Rust adapter keeps the noise filter, progress and GPU-fault logic. Identical
   output by construction. Process exit frees GPU memory, which also replaces `release()`.
2. **Later (native): `ct2rs` + `ort` for Silero VAD**, porting faster-whisper's `transcribe()` loop
   (VAD chunking, prompt tokens, temperature fallback, compression ratio, word alignment merge).

Parity risk: **high** for a native port (word boundaries and times differ by tens of ms, VAD chunk
edges, beam ties on GPU), **low** for the sidecar. Detection: record `(audio file, settings) ->
Transcript` cases on CPU `int8` (deterministic) for short Vietnamese clips, compare word text exactly
and times with a tolerance (proposal: 0.05 s, must be an owner decision since ADR-003 says 1e-9);
GPU float16 runs compared only on word text.

Fallback: the sidecar itself (subprocess, argument list, timeout, tree kill as in `process.py`).

Open question: is a Python sidecar acceptable for the Rust binary at cutover (ADR-001 says every
runtime entry point is Rust), and what timing tolerance counts as "equal" for transcripts?

## Re-check (2026-12-04)

Checked against the `ct2rs` 0.11.4 source: it does return word timings (`whisper.rs`, `struct Word`,
`Segment::words`), so word timing need not be ported from faster-whisper. Whether its alignment
gives the same times as faster-whisper is open, and is measured against recorded cases within
ADR-012's 0.05 s. The prompt is fixed (`whisper.rs:420`, no initial prompt) and there is no VAD:
both confirmed.
