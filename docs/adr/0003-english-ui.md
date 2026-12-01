# ADR 0003: The Studio web UI is in English

- Date: 2026-11-22
- Status: accepted (decision of the project owner)

## Context

The original design said "Vietnamese first". The owner asked for the whole interface to be in English, to
look professional and to be usable by contributors and users anywhere.

## Decision

- The SPA's default and fallback language is `en`. `vi.json` stays as a partial translation (the i18n
  mechanism is unchanged), so a Vietnamese translation can be completed later.
- Dates and numbers use the `en-US` format; `<html lang="en">`.
- Backend strings that reach the UI (job steps and results, problem+json error messages, OpenAPI
  descriptions, the `serve` command) are written in English.
- **Unchanged:** everything in the clip itself (hook, caption, hashtags, subtitles, channel names, search
  queries, hype words, caption templates) stays Vietnamese. It is content for a Vietnamese TikTok audience,
  not interface.

## Consequences

New screens write `en.json` first. The older engine CLI commands (`vicecut run`, `scan-vod`, ...) still print
some Vietnamese; translating them is out of scope for this ADR.
