# ADR 0001: Split `HookWriter` from the judge, two controlled hook-writing steps

- Status: accepted
- Date: 2026-11-21

## Context

The hook (the big text in the first 2-4 seconds of a clip) was written by the LLM together with the scoring
in `adapters/llm/judge.py`. The results were often generic ("An extremely tense moment of X 😱") and did not
use the funniest line of the clip itself. The judge also spent effort writing hooks for clips that would be
rejected anyway.

## Decision

1. **A new port, `HookWriter`**, separate from `MomentJudge`. The judge only scores and writes the caption.
   `ClipPipeline` calls `HookWriter` only for clips above the score threshold.
2. **Pure domain**: `HookCandidate` (value object, `QUOTE | CREATIVE`), `HookPolicy` (length, balanced
   two-line wrapping, links/@/#, emoji, banned terms, prompt-injection echo, a quote must match the
   transcript by accent-insensitive fuzzy match ≥ 0.8), `wrap_hook`, `choose_hook` per `HookStrategy`,
   `QuoteHeuristic`, and a timestamped transcript with a marker where chat exploded.
3. **Two-step LLM adapter** (`LlmHookWriter`): step A generates 3 QUOTE and 3 CREATIVE candidates
   (temperature 0.8); step B rates how funny the candidates that passed the policy are (temperature 0.2).
   The domain picks by score and strategy. A schema mismatch is retried once, then escalated to the
   fallback. Prompts live in files (`adapters/llm/prompts/*.txt`, overridable with `hook.prompt_dir`).
4. **Composite + Fallback** (already used for `FallbackJudge`) is applied again as
   `FallbackHookWriter(LlmHookWriter, HeuristicHookWriter)`. That is why this needs an ADR: the same
   pattern in a new place.
5. **`HookContext` + `HookContextStore`** keep what a clip was made from (transcript, timed chat, spike
   position, paths) as JSON next to the footage, so `vicecut rehook` can write a new hook without
   transcribing again. For older clips without context, `HookContextRebuilder` transcribes the footage
   again (without chat).
6. **New data on `MomentCandidate`**: `spike_offset_s` (the spike's time from the clip start) and
   `chat_lines` (chat samples with relative timestamps).

## Consequences

- One or two extra LLM calls per clip that passes the threshold; rejected clips cost nothing extra.
- The hook no longer colours "keywords" chosen by the LLM. The quoted part is highlighted instead (the
  colour comes from `render.highlight_colour`).
- Re-writing a hook is a CLI command and a `RehookClipJob` in Studio.
