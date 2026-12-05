"""Record what the Python domain answers, as JSON fixtures the Rust tests compare against.

``rust-anything bridge`` cannot take dataclasses (rust/DECISIONS.md, ADR-020), so pure functions
and value objects are pinned here instead: each builder calls the original on hard inputs
(Vietnamese text, look-alike Unicode, edge numbers) and stores inputs and answers; one module
of ``builders/`` per fixture file. Run
``python rust/tools/record_fixtures.py`` after a change to the Python domain; ``--check`` fails
when a stored fixture no longer matches the Python code.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from builders.eta import eta
from builders.hooks import hooks
from builders.language import language
from builders.passwords import passwords
from builders.progress import progress
from builders.python_text import python_text
from builders.retry import retry
from builders.screen import screen
from builders.settings_validation import settings_validation
from builders.storage_policy import storage_policy
from builders.topics import topics
from builders.wave1 import wave1

FIXTURES = Path(__file__).resolve().parents[1] / "crates" / "vicecut-domain" / "tests" / "fixtures"

BUILDERS: dict[str, Callable[[], dict[str, object]]] = {
    "topics": topics,
    "eta": eta,
    "language": language,
    "python_text": python_text,
    "wave1": wave1,
    "passwords": passwords,
    "retry": retry,
    "screen": screen,
    "settings_validation": settings_validation,
    "hooks": hooks,
    "progress": progress,
    "storage_policy": storage_policy,
}


def render(build: Callable[[], dict[str, object]]) -> str:
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when a fixture is stale")
    args = parser.parse_args()
    stale = []
    for name, build in BUILDERS.items():
        path, text = FIXTURES / f"{name}.json", render(build)
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    if stale:
        print(f"stale fixtures (run python rust/tools/record_fixtures.py): {', '.join(stale)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
