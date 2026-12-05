"""Release plumbing: one version everywhere, and release notes taken from the changelog."""

from __future__ import annotations

import importlib.util
import json
import tomllib
from pathlib import Path
from types import ModuleType

import pytest
from fastapi.testclient import TestClient

from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import build_studio

PYTHON = Path(__file__).resolve().parents[2]  # pyproject.toml, scripts/
ROOT = PYTHON.parent  # web/, CHANGELOG.md


def load_script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, PYTHON / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_version_is_the_same_in_the_python_and_web_packages() -> None:
    python = tomllib.loads((PYTHON / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    web = json.loads((ROOT / "web" / "package.json").read_text("utf-8"))["version"]
    assert python == web


def test_the_api_reports_that_version(tmp_path: Path) -> None:
    python = tomllib.loads((PYTHON / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    studio = build_studio(DemoStudioAdapters(tmp_path, step_s=0.0), demo=True, spa_dir=tmp_path)
    try:
        api = TestClient(studio.app)
        assert api.get("/api/v1/version").json() == {"version": python}
        assert api.get("/api/v1/system/info").json()["version"] == python
    finally:
        studio.shutdown()


def test_the_changelog_has_a_section_for_the_current_version() -> None:
    notes = load_script("changelog_notes")
    version = tomllib.loads((PYTHON / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    assert notes.notes_for(version, (ROOT / "CHANGELOG.md").read_text("utf-8"))


class TestChangelogNotes:
    TEXT = (
        "# Changelog\n\n## [Unreleased]\n\nlater\n\n"
        "## [0.2.0] - 2026-12-01\n\n### Added\n\n- b\n\n"
        "## [0.1.0] - 2026-11-22\n\n- a\n"
    )

    def test_takes_only_the_requested_section(self) -> None:
        notes = load_script("changelog_notes")
        assert notes.notes_for("0.2.0", self.TEXT) == "### Added\n\n- b"
        assert notes.notes_for("0.1.0", self.TEXT) == "- a"

    def test_a_missing_version_is_an_error(self) -> None:
        notes = load_script("changelog_notes")
        with pytest.raises(SystemExit, match=r"no section for version 9\.9\.9"):
            notes.notes_for("9.9.9", self.TEXT)
