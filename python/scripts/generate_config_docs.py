"""Regenerate docs/configuration.md from the settings schema, the defaults and the UI labels.

    python python/scripts/generate_config_docs.py          # rewrite the file
    python python/scripts/generate_config_docs.py --check  # CI: fail when the file is out of date

The single sources are ``vicecut.domain.settings_fields.SCHEMA`` (limits, units, choices, when a
change applies), ``AppSettings`` (defaults) and ``web/src/shared/i18n/en.json`` (labels and help).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from vicecut.domain.app_settings import AppSettings
from vicecut.domain.settings_fields import SCHEMA
from vicecut.domain.settings_schema import FieldKind, FieldSpec

ROOT = Path(__file__).resolve().parents[2]  # <repo>/python/scripts/x.py -> <repo>
OUTPUT = ROOT / "docs" / "configuration.md"
LABELS = ROOT / "web" / "src" / "shared" / "i18n" / "en.json"
SECTION_ORDER = (
    "detection", "ai", "render", "publishing", "discovery", "videos", "live", "moments", "notifications", "storage"
)  # fmt: skip

HEADER = """# Configuration

Almost everything is configured in the web UI (**Settings**), stored in the database and applied while the
engine runs where possible. This page lists every setting with its default, limits and when a change takes
effect. It is generated from the code by `python python/scripts/generate_config_docs.py`; do not edit it by hand.

**When a change applies:** *immediately* = the next clip, tick or candidate uses it; *new sessions* = live
streams started after saving; *engine restart* = needs an engine restart.

Settings that stay in `config.toml` (data folder, log level, TikTok selectors, fonts folder, ...) are shown
read-only under **Settings > System**. On the first run Studio imports `config.toml` once; afterwards the
database wins. Secrets (API keys, tokens, optional YouTube cookies) are write-only in the UI and may also
come from environment variables: see `.env.example`.

Fields marked **Vietnamese** hold text the audience sees (hashtags, caption template, hype words, search
queries): keep them in Vietnamese.
"""

APPLY_LABEL = {1: "immediately", 2: "new sessions", 3: "engine restart"}


def default_of(settings: AppSettings, spec: FieldSpec) -> object:
    section = asdict(settings)[spec.section]
    return section[spec.name]


def show(value: object) -> str:
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, list | tuple):
        return ", ".join(str(v) for v in value) if value else "(none)"
    if value == "":
        return "(blank)"
    return str(value)


def limits(spec: FieldSpec) -> str:
    unit = f" {spec.unit}" if spec.unit else ""
    if spec.kind is FieldKind.ENUM:
        return " / ".join(spec.choices)
    if spec.minimum is not None and spec.maximum is not None:
        return f"{spec.minimum:g} to {spec.maximum:g}{unit}"
    return unit.strip() or "-"


def row(spec: FieldSpec, labels: dict[str, dict[str, str]], settings: AppSettings) -> str:
    text = labels.get(spec.section, {}).get(spec.name, {})
    label = text.get("label", spec.name)
    help_text = text.get("help", "").replace("|", "/")
    flags = " **Vietnamese**." if spec.content_vi else ""
    default = show(default_of(settings, spec)).replace("|", "/")
    if len(default) > 60:
        default = default[:57] + "..."
    apply = APPLY_LABEL[int(spec.apply)]
    return (
        f"| `{spec.path}` | {label} | `{default}` | {limits(spec)} | {apply} | {help_text}{flags} |"
    )


def render() -> str:
    labels = json.loads(LABELS.read_text(encoding="utf-8"))["settings"]["fields"]
    sections = json.loads(LABELS.read_text(encoding="utf-8"))["settings"]["sections"]
    settings = AppSettings()
    parts = [HEADER.strip()]
    for section in SECTION_ORDER:
        specs = [s for s in SCHEMA if s.section == section]
        lines = [
            f"## {sections.get(section, section.title())}",
            "",
            "| Setting | Name | Default | Limits | Applies | What it does |",
            "|---|---|---|---|---|---|",
            *(row(spec, labels, settings) for spec in specs),
        ]
        parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--check", action="store_true", help="fail when the file is out of date")
    args = parser.parse_args()
    text = render()
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current.replace("\r\n", "\n") != text:
            print(
                "docs/configuration.md is out of date: run python python/scripts/generate_config_docs.py",
                file=sys.stderr,
            )
            return 1
        print("docs/configuration.md is up to date")
        return 0
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(SCHEMA)} settings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
