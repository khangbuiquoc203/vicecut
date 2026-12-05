"""Regenerate THIRD_PARTY_NOTICES.md and enforce the licence policy.

    python python/scripts/third_party_notices.py          # rewrite THIRD_PARTY_NOTICES.md
    python python/scripts/third_party_notices.py --check  # CI: fail on GPL/AGPL/unknown licences

Python side: ``pip-licenses`` over the runtime dependency closure of ``vicecut`` (optional extras
such as ``gpu`` and ``quality`` are not part of the wheel's required dependencies and are noted
separately). Web side: the production packages listed in ``web/package-lock.json``.
Needs: ``pip install pip-licenses`` and ``cd web && npm ci``.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[2]  # <repo>/python/scripts/x.py -> <repo>
WEB = ROOT / "web"
OUTPUT = ROOT / "THIRD_PARTY_NOTICES.md"
OFL_TEXT = ROOT / "assets" / "fonts" / "OFL.txt"
# GPL and AGPL are not allowed in what we distribute; LGPL (dynamic linking) is reported, not blocked.
FORBIDDEN = re.compile(r"(?<!L)GPL|AGPL", re.IGNORECASE)
UNKNOWN = {"", "UNKNOWN", "?"}


@dataclass(frozen=True)
class Package:
    name: str
    version: str
    license: str
    url: str


def normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def runtime_closure(root: str = "vicecut") -> list[str]:
    """Names of every distribution ``root`` needs at runtime (extras excluded)."""
    seen: dict[str, str] = {}

    def visit(name: str) -> None:
        key = normalise(name)
        if key in seen:
            return
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            return
        seen[key] = dist.metadata["Name"]
        for line in dist.requires or []:
            req = Requirement(line)
            if req.marker is not None and not req.marker.evaluate({"extra": ""}):
                continue
            visit(req.name)

    for line in metadata.requires(root) or []:
        req = Requirement(line)
        if req.marker is not None and "extra" in str(req.marker):
            continue
        visit(req.name)
    return sorted(seen.values(), key=str.lower)


def python_packages() -> list[Package]:
    names = runtime_closure()
    command = [sys.executable, "-m", "piplicenses", "--format=json", "--with-urls", "--from=mixed",
               "--packages", *names]  # fmt: skip
    out = subprocess.run(command, capture_output=True, text=True, check=True, cwd=ROOT).stdout
    rows = json.loads(out)
    return [
        Package(r["Name"], r["Version"], licence_name(r["Name"], r["License"]), r.get("URL", ""))
        for r in rows
    ]


def licence_name(name: str, reported: str) -> str:
    """The licence as a name. Some wheels put the whole licence text in the License field, with
    the texts of bundled libraries appended (SciPy's Linux wheel adds libgfortran: GPL with the
    GCC runtime library exception). Matching the policy against that prose finds "GPL" where no
    GPL code is linked, so a multi-line field is replaced by the SPDX expression or the licence
    classifiers the package declares."""
    if "\n" not in reported:
        return reported
    meta = metadata.distribution(name).metadata
    if meta.get("License-Expression"):
        return str(meta["License-Expression"])
    classifiers = [
        c.rsplit(" :: ", 1)[-1]
        for c in meta.get_all("Classifier") or []
        if c.startswith("License ::")
    ]
    return "; ".join(classifiers) or reported


def npm_packages() -> list[Package]:
    """The production packages of the web UI, read from package-lock.json: npm marks every
    package only the tooling needs with ``dev``, and records each package's licence."""
    lock = json.loads((WEB / "package-lock.json").read_text(encoding="utf-8"))
    packages = []
    for path, info in lock["packages"].items():
        if not path or info.get("dev") or info.get("devOptional"):
            continue  # "" is the web UI itself
        name = path.rpartition("node_modules/")[2]
        licence = str(info.get("license", "UNKNOWN"))
        packages.append(Package(name, str(info.get("version", "")), licence, repository(path)))
    return sorted(packages, key=lambda p: p.name.lower())


def repository(path: str) -> str:
    """The package's repository as a web link, from its package.json (empty when not installed)."""
    manifest = WEB / path / "package.json"
    if not manifest.exists():
        return ""
    repo = json.loads(manifest.read_text(encoding="utf-8")).get("repository", "")
    url = str(repo.get("url", "") if isinstance(repo, dict) else repo)
    url = re.sub(r"^git\+|\.git$|/$", "", url).replace("git://", "https://")
    url = re.sub(r"^(ssh://)?git@([^:/]+)[:/]", r"https://\2/", url)  # git@github.com:owner/repo
    url = re.sub(r"^github:", "", url)
    if url.startswith("http"):
        return url
    return f"https://github.com/{url}" if url.count("/") == 1 else ""  # "owner/repo" shorthand


def violations(packages: list[Package], where: str) -> list[str]:
    problems = []
    for package in packages:
        if FORBIDDEN.search(package.license):
            problems.append(
                f"{where}: {package.name} {package.version} is {package.license} (GPL/AGPL)"
            )
        elif package.license.strip() in UNKNOWN:
            problems.append(f"{where}: {package.name} {package.version} has no licence information")
    return problems


def table(packages: list[Package]) -> str:
    rows = ["| Package | Version | Licence |", "|---|---|---|"]
    for p in packages:
        label = f"[{p.name}]({p.url})" if p.url.startswith("http") else p.name
        rows.append(f"| {label} | {p.version} | {p.license.replace('|', '/')} |")
    return "\n".join(rows)


def font_copyrights() -> list[str]:
    lines = []
    for licence_file in sorted((WEB / "node_modules" / "@fontsource").glob("*/LICENSE")):
        first = next(
            (
                ln.strip()
                for ln in licence_file.read_text(encoding="utf-8").splitlines()
                if "Copyright" in ln
            ),
            "",
        )
        lines.append(f"- `@fontsource/{licence_file.parent.name}`: {first}")
    return lines


HEADER = """# Third-party notices

ViceCut itself is MIT licensed (see [LICENSE](LICENSE)). It is built on the open-source software
below. This file is generated by `python python/scripts/third_party_notices.py`; do not edit it by hand.

CI fails when a GPL or AGPL licence appears in the runtime dependencies of the wheel or in the
production dependencies of the web bundle.
"""

FFMPEG = """## ffmpeg and bundled native libraries

- **ffmpeg** is called as an external program (never linked into ViceCut). The Docker image installs the
  Debian `ffmpeg` package, whose build includes GPL-licensed components (libx264 and others). If you
  redistribute that image you must also make the corresponding source available: Debian provides it at
  <https://sources.debian.org/src/ffmpeg/> and the package licence texts are in
  `/usr/share/doc/ffmpeg/copyright` inside the image. The ViceCut wheel does not contain ffmpeg.
- The Python wheels `av` (PyAV) and `opencv-python-headless` bundle their own FFmpeg shared libraries
  under the LGPL-2.1-or-later; their licence files ship inside those wheels.
- **Chromium** (installed by Playwright for the optional browser publishing mode) and **Ollama** (the
  local language-model server, a separate container in `docker-compose.yml`) are not part of ViceCut and
  are covered by their own licences.
- **Optional extras** are not required dependencies of the wheel: `vicecut[gpu]` pulls NVIDIA's
  cuBLAS/cuDNN runtime libraries (NVIDIA proprietary licence, redistributable only under NVIDIA's terms) and
  `vicecut[quality]` pulls PyTorch, torchaudio and Demucs. Review their licences before redistributing an
  environment that includes them.
- The **YuNet face detection model** (`python/src/vicecut/adapters/media/face_model/face_detection_yunet_2023mar.onnx`,
  from OpenCV Zoo) ships in the wheel under the MIT licence, Copyright (c) 2020 Shiqi Yu; the licence text
  is next to it (`LICENSE.yunet`).
- **Models** (Whisper / PhoWhisper, language models pulled through Ollama) are downloaded by the user and
  carry their own licences.
"""


def render(py: list[Package], npm: list[Package]) -> str:
    ofl = (
        OFL_TEXT.read_text(encoding="utf-8").strip() if OFL_TEXT.exists() else "(OFL.txt not found)"
    )
    fonts = "\n".join(font_copyrights())
    return (
        "\n\n".join(
            [
                HEADER.strip(),
                f"## Python runtime dependencies ({len(py)})\n\n{table(py)}",
                f"## Web UI production dependencies ({len(npm)})\n\n{table(npm)}",
                FFMPEG.strip(),
                "## Fonts (SIL Open Font License 1.1)\n\n"
                "`assets/fonts/BeVietnamPro-*.ttf` (used to burn Vietnamese subtitles into clips) and the web UI's "
                "Be Vietnam Pro, Source Serif 4 and JetBrains Mono (`@fontsource`) are licensed under the SIL OFL 1.1. "
                f"Copyright notices of the web fonts:\n\n{fonts}\n\n"
                f"Full licence text (as shipped with Be Vietnam Pro):\n\n```text\n{ofl}\n```",
            ]
        )
        + "\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--check", action="store_true", help="only enforce the licence policy")
    args = parser.parse_args()
    py, npm = python_packages(), npm_packages()
    problems = violations(py, "python") + violations(npm, "npm")
    for problem in problems:
        print(f"::error::{problem}" if args.check else problem, file=sys.stderr)
    if problems:
        return 1
    if args.check:
        print(f"licence policy ok: {len(py)} Python and {len(npm)} npm packages")
        return 0
    OUTPUT.write_text(render(py, npm), encoding="utf-8")
    print(f"wrote {OUTPUT.name}: {len(py)} Python and {len(npm)} npm packages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
