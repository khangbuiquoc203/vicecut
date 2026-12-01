# ADR 0013: AI work runs several requests at once

- Status: accepted (2026-11-30)
- Context: the owner found a scan of a 4.4-hour upload far too slow. Measured per step (3-clip scans):
  - per region: AI trim 6 s and AI rating 6.5 s;
  - per checked clip: picture check 10.7 s;
  - per kept clip: AI hook 15 s and AI subtitle review 6 s;
  - reading the speech (ADR 0012): about 15 s for each four-minute chunk.

  Every AI request was sent alone, one after another. A 22-clip scan had about 33 regions, 44 picture
  checks and 66 speech chunks, so it took close to an hour.

## Decision

- **Several AI requests at once** (`ai.llm_parallel`, default 4). Ollama serves them together. The
  same request sent 8 times: 27.8 s one at a time, 13.4 s with 2 at once, 11.9 s with 4 at once (2.3
  times the throughput). Ollama allocates its parallel slots when it loads a model, so this costs no
  extra GPU memory.
- `application.parallel.in_parallel` / `reporting` run work in threads and keep the job's progress:
  workers forward notes, item states and finished items (the tracker is thread-safe). Moving the
  job's stage stays the caller's.
- Where it applies:
  - **Regions**: each downloaded region is transcribed, trimmed and rated by one worker while the
    others download. Whisper takes them one at a time behind its model lock; meanwhile the language
    model answers the others. `application.region_analysis` holds this code, taken out of `vod.py`.
  - **Picture checks**: in rounds of the clips still missing, all at once. 1.5 times the clips asked
    for are checked, no longer 2 times.
  - **Finishing**: the AI subtitle review and the hooks run several at once. The full transcription
    stays one at a time. Two encodes run together.
  - **Speech**: the chunks are read several at once. A chunk with fewer than 5 lines (music, a menu)
    is not sent.
- The whole-video speech pass keeps a batch size of 16. 32 was no faster (9.4 s against 9.7 s for
  20 minutes of audio, about 120 times real time).
- **The regions reuse the whole-video speech.** A real scan (4.4-hour upload, 22 clips, 44 minutes)
  spent 9 minutes on the regions, most of it transcribing each region again while the language model
  waited. When the speech source has transcribed the video, a region's words are cut from that
  transcript (`ScanContext.heard`, then `ScanPlan.speech`, then `RegionContext.speech`) and no
  region goes through Whisper. The kept clips still get the full transcription. A live replay
  (read through its chat) still transcribes its regions.
- **A background source reports live once the scan waits for it.** Its log lines are kept until
  then; from that moment its lines and its progress (audio download, transcription, "part 12 of 66")
  reach the job at once. Before, the "Reading the speech" stage showed nothing for ten minutes.

## Consequences

- Ollama must allow the parallel requests (`OLLAMA_NUM_PARALLEL`, 4 on this machine's default). With
  a lower server limit, the extra requests wait in the server's queue, which is no slower than before.
- Log lines of parallel regions interleave, and a region's lines no longer come in a block.
- The regions are chosen from the fast model's words (large-v3-turbo, greedy). The trim can be a
  word off where the full model would have heard better; the kept clip's subtitles are not affected.
- Two encodes at once use more CPU while the clips render.
- Measured on this machine after the change (2026-12-01): a 55-minute upload, 8 regions, 5 clips in
  9.5 minutes (speech 2 min, regions 2.3 min, picture checks 1 min, finishing 5 min). The language
  model is now the limit: each region costs two requests (trim, rating) and each kept clip two to
  three (review, hook). A smaller model is the next lever, and a choice of quality for the owner.
