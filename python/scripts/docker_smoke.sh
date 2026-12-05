#!/usr/bin/env bash
# Smoke test for the Docker image: `vicecut serve` starts, answers /healthz, serves the web UI,
# refuses anonymous API calls, runs as a non-root user and reports itself healthy.
#
#   python/scripts/docker_smoke.sh vicecut:test
set -euo pipefail

IMAGE="${1:?usage: docker_smoke.sh IMAGE}"
NAME="vicecut-smoke-$$"
PORT="${SMOKE_PORT:-18080}"
WORK="$(mktemp -d)"
chmod 777 "$WORK"  # the container runs as uid 10001, not as the user who made the folder
PASSWORD="$(head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 20)"

cleanup() {
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  # The files belong to the container user (uid 10001): remove them from inside, then the folder.
  docker run --rm -v "$WORK:/workspace" --entrypoint sh "$IMAGE" -c 'rm -rf /workspace/* /workspace/.[!.]*'     >/dev/null 2>&1 || true
  rm -rf "$WORK" 2>/dev/null || true
}
trap cleanup EXIT

docker run --rm -v "$WORK:/workspace" "$IMAGE" init >/dev/null
docker run -d --name "$NAME" -e "VICECUT_PASSWORD=$PASSWORD" -p "127.0.0.1:$PORT:8080" \
  -v "$WORK:/workspace" "$IMAGE" >/dev/null

for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:$PORT/api/v1/healthz" >/dev/null 2>&1; then break; fi
  sleep 2
done

echo "healthz:     $(curl -fsS "http://127.0.0.1:$PORT/api/v1/healthz")"
curl -fsS "http://127.0.0.1:$PORT/" | grep -q '<div id="root">' && echo "web UI:      served"
code="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/api/v1/engine")"
[ "$code" = "401" ] && echo "anonymous:   401 (as expected)" || { echo "anonymous API call returned $code"; exit 1; }
uid="$(docker exec "$NAME" id -u)"
[ "$uid" != "0" ] && echo "user:        uid $uid (not root)" || { echo "container runs as root"; exit 1; }
docker exec "$NAME" ffmpeg -version | head -n 1
docker exec "$NAME" deno --version | head -n 1

for _ in $(seq 1 20); do
  status="$(docker inspect --format '{{.State.Health.Status}}' "$NAME")"
  [ "$status" = "healthy" ] && break
  sleep 5
done
echo "healthcheck: $status"
[ "$status" = "healthy" ]
