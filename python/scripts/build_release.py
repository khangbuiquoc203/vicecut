"""Build the wheel with the web UI inside: ``npm run build`` -> copy -> ``python -m build``.

Usage (from the repository root, with Node.js and the ``build`` package available):

    python python/scripts/build_release.py

The wheel goes to ``dist/`` at the repository root.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

PYTHON = Path(__file__).resolve().parents[1]  # the Python project: pyproject.toml, src/
ROOT = PYTHON.parent
WEB = ROOT / "web"
EMBEDDED = PYTHON / "src" / "vicecut" / "_spa"


def run(command: list[str], cwd: Path) -> None:
    print(f"$ {' '.join(command)}  (in {cwd.relative_to(ROOT) if cwd != ROOT else '.'})")
    subprocess.run(command, cwd=cwd, check=True)  # fixed argument list, no shell


def main() -> int:
    npm = shutil.which("npm")
    if npm is None:
        print("npm was not found: install Node.js 20+ to build the web UI.", file=sys.stderr)
        return 1
    run([npm, "ci"], WEB)
    run([npm, "run", "build"], WEB)
    shutil.rmtree(EMBEDDED, ignore_errors=True)
    shutil.copytree(WEB / "dist", EMBEDDED)
    try:
        run([sys.executable, "-m", "build", "--wheel", "--outdir", str(ROOT / "dist")], PYTHON)
    finally:
        shutil.rmtree(EMBEDDED, ignore_errors=True)  # keep the working tree clean
    print("Wheel written to dist/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
