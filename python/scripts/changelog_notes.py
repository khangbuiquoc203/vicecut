"""Print the CHANGELOG.md section of one version (used for the GitHub Release body).

python python/scripts/changelog_notes.py 0.1.0
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parents[2] / "CHANGELOG.md"  # <repo>/python/scripts -> <repo>


def notes_for(version: str, text: str) -> str:
    """The body under ``## [version]`` up to the next ``## `` heading; raises if it is missing."""
    heading = re.compile(rf"^## \[{re.escape(version)}\].*$", re.MULTILINE)
    match = heading.search(text)
    if match is None:
        raise SystemExit(f"CHANGELOG.md has no section for version {version}")
    rest = text[match.end() :]
    following = re.search(r"^## ", rest, re.MULTILINE)
    return (rest[: following.start()] if following else rest).strip()


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    print(notes_for(sys.argv[1].removeprefix("v"), CHANGELOG.read_text(encoding="utf-8")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
