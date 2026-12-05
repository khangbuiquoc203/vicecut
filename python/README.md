# ViceCut

ViceCut watches the Vietnamese GTA 6 (GTA VI) scene for you. It finds the moments worth sharing in the
finished live streams and uploads of the channels you follow, cuts them into vertical clips with
word-by-word Vietnamese subtitles and a meme-style hook, and queues them for TikTok once you approve them.
Everything runs on your own machine with local AI models.

This is the Python backend, with the web UI (ViceCut Studio) built in. The project's home, with
screenshots, the full guide and the Rust backend, is the
[GitHub repository](https://github.com/khangbuiquoc203/vicecut).

## Install

```bash
pipx install vicecut                                   # web UI included, no Node.js needed
vicecut serve                                          # → http://127.0.0.1:8080
```

ViceCut also needs ffmpeg 6+ (with libass and libx264), [deno](https://deno.com) (yt-dlp needs it for
YouTube) and, recommended, [Ollama](https://ollama.com). The setup wizard tells you what is missing and
how to install it. A Docker image and the full walkthrough are in
[Getting started](https://github.com/khangbuiquoc203/vicecut/blob/main/docs/getting-started.md).

## Command line

Everything also runs headless: `vicecut run` (find → scan → cut → score → render → queue → post),
`vicecut scan-vod <url>`, `vicecut queue`, `vicecut approve <id>`, `vicecut rehook <clip>`,
`vicecut status`. `vicecut --help` lists them all.

## Safe by default

Posting is a dry run until you turn it on, Studio listens on 127.0.0.1 only, and secrets entered in the
UI are stored encrypted and never sent back. ViceCut has no captcha, bot-check or fingerprint evasion and
will not accept any.

## Disclaimer and licence

The code is MIT. The licence covers the code only: it does not give anyone the right to cut or repost a
stream, and the person who runs the program is responsible for copyright and for the platforms' terms.
ViceCut is not affiliated with Rockstar Games, YouTube, Google, TikTok or ByteDance. Read the full
[disclaimer](https://github.com/khangbuiquoc203/vicecut/blob/main/DISCLAIMER.md) and
[notice](https://github.com/khangbuiquoc203/vicecut/blob/main/NOTICE.md).
