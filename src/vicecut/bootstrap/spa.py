"""Where the built web UI lives: inside the installed package (wheel / Docker), else in the repo."""

from __future__ import annotations

from pathlib import Path

EMBEDDED = Path(__file__).resolve().parents[1] / "_spa"  # copied in by scripts/build_release.py
SOURCE_TREE = Path(__file__).resolve().parents[3] / "web" / "dist"  # `npm run build` in a checkout


def spa_directory(embedded: Path = EMBEDDED, source_tree: Path = SOURCE_TREE) -> Path:
    """The embedded build when present, else the checkout's; the latter even if it is missing
    (Studio then serves the API only and says so)."""
    return embedded if (embedded / "index.html").is_file() else source_tree
