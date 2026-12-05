"""Where the built web UI lives: inside the installed package (wheel / Docker), else in the repo."""

from __future__ import annotations

from pathlib import Path

# Copied in by python/scripts/build_release.py (wheel) or the Dockerfile.
EMBEDDED = Path(__file__).resolve().parents[1] / "_spa"
# `npm run build` in a checkout: <repo>/python/src/vicecut/bootstrap/spa.py -> <repo>/web/dist
SOURCE_TREE = Path(__file__).resolve().parents[4] / "web" / "dist"


def spa_directory(embedded: Path = EMBEDDED, source_tree: Path = SOURCE_TREE) -> Path:
    """The embedded build when present, else the checkout's; the latter even if it is missing
    (Studio then serves the API only and says so)."""
    return embedded if (embedded / "index.html").is_file() else source_tree
