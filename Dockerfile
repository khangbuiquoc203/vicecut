# syntax=docker/dockerfile:1

# --- 1. Build the web UI --------------------------------------------------------------------
FROM node:25-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

# --- 2. Runtime: Python + ffmpeg + Chromium, with the web UI inside the package ---------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core fonts-noto-color-emoji \
 && rm -rf /var/lib/apt/lists/*

# deno lets yt-dlp solve YouTube's JavaScript challenges (pinned official image).
COPY --from=denoland/deno:bin-2.6.0 /deno /usr/local/bin/deno

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY --from=web /web/dist ./src/vicecut/_spa
RUN pip install --no-cache-dir . \
 && playwright install --with-deps chromium

RUN useradd --create-home --uid 10001 vicecut \
 && mkdir -p /workspace && chown vicecut:vicecut /workspace
USER vicecut

# config.toml, .env-provided secrets and the data/ folder live in the mounted /workspace volume.
WORKDIR /workspace
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/api/v1/healthz', timeout=3)"
ENTRYPOINT ["vicecut"]
# Studio (web UI + engine controls). Listening beyond the container needs VICECUT_PASSWORD.
CMD ["serve", "--host", "0.0.0.0", "--port", "8080"]
