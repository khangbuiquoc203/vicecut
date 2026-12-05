# Getting started

Goal: from a fresh clone to your first clip in about 15 minutes. Nothing is posted anywhere unless you switch
posting on yourself.

## 0. Look around first (2 minutes, no setup)

```bash
pip install -e ./python
vicecut serve --demo        # http://127.0.0.1:8080, simulated data, calls no real service
```

`vicecut serve --demo --first-run` behaves like a brand-new installation, so you can walk through the setup
wizard without touching anything real.

## 1. Choose how to run it

### Docker (recommended for a server or a clean machine)

```bash
cp .env.example .env                          # set VICECUT_PASSWORD (required, see below)
docker compose up -d                          # Studio at http://127.0.0.1:8080
```

The first start creates `workspace/config.toml` with sensible defaults (the judge points at the bundled
Ollama service). The compose file starts an Ollama container too. On the first start, pull an AI model from the setup wizard (or
`docker compose exec ollama ollama pull qwen2.5:7b-instruct`). For an NVIDIA GPU, uncomment the `deploy` block
in `docker-compose.yml`.

### On your own machine

Requirements: Python 3.12+, ffmpeg 6+ (with libass and libx264), [deno](https://deno.com) (yt-dlp needs it for
YouTube), and, recommended, [Ollama](https://ollama.com) and a font with Vietnamese diacritics.

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ./python
cd web && npm ci && npm run build && cd ..               # build the web UI once (Node.js 20+)
vicecut init                                            # config.toml, data/ and the database
vicecut serve
```

A wheel with the UI already inside comes from `python python/scripts/build_release.py`, so installing it needs no Node.js.

Windows with an NVIDIA GPU: see [README.md](../README.md#windows--nvidia-gpu).

## 2. The setup wizard

Open <http://127.0.0.1:8080>. A new installation goes straight to the wizard:

1. **System check**: ffmpeg, fonts, disk space, Ollama, the speech model, YouTube access, and more. Anything
   marked *Blocking* must be fixed (each item says how, for your operating system); press *Check again*.
2. **AI models**: ViceCut recommends Whisper and LLM models for your hardware, downloads them with a progress
   bar, and saves the settings. No Ollama? Choose *Continue without AI*: clips are then ranked by chat activity.
3. **Publishing**: leave it on *Save only (safe)*. Clips and captions are written to `data/dry-run/`.
4. **Streamers**: add the YouTube channels you want clips from, and decide whether ViceCut may look for
   popular live streams itself (suggestions appear on the Discover page).
5. **Test run**: paste the link of a finished live stream. You get your first clip without waiting for a live.

You can leave and resume; you can also skip it and run it again from **Settings > System**.

![The AI models step of the setup wizard](images/wizard-models.png)

## 3. Day to day

- Press **Start engine** in the top bar. ViceCut finds the finished GTA 6 videos of your streamers, scans each
  one once (about 5 clips per hour of video) and renders the clips. **Discover** lists other Vietnamese GTA 6
  videos of the week; *Scan* one, or let the autopilot scan the most watched (`videos.auto_scan`). Recording
  live streams is off by default (`live.enabled`).
- Follow a scan on **Jobs**: each stage, a progress bar, the log and the time per step.
- Review clips on **Clips**: watch, edit the caption and hashtags, approve or reject. Approved clips go to
  **Publishing**.

  ![Reviewing a clip](images/clip-review.png)

- Everything tunable is under **Settings**, and most changes apply while the engine runs. See
  [configuration.md](configuration.md).

## 4. Opening Studio to your network

Studio listens on `127.0.0.1` only. To reach it from another machine, set a password first (the server refuses
otherwise), then bind to the address you want:

```bash
vicecut set-password            # or set VICECUT_PASSWORD in .env / the environment
vicecut serve --host 0.0.0.0
```

Studio does not terminate TLS: put a reverse proxy in front of it if you expose it beyond a trusted network.
See [SECURITY.md](../SECURITY.md).

## 5. If YouTube asks you to sign in

Sometimes YouTube answers yt-dlp with "Sign in to confirm you're not a bot". ViceCut does not bypass that. You
can give yt-dlp the cookies of **your own** account under **Settings > Live** (a `cookies.txt` file, or the name
of a browser: chrome, firefox, edge). Cookies grant access to your YouTube session, so never share the file.
More in [troubleshooting.md](troubleshooting.md).
