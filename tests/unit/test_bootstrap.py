from importlib import resources
from pathlib import Path

import pytest

from vicecut import __version__
from vicecut.bootstrap.cli import build_parser, main
from vicecut.bootstrap.config import load_config
from vicecut.bootstrap.container import Container
from vicecut.bootstrap.factories.real import RealStudioAdapters
from vicecut.bootstrap.studio import build_studio
from vicecut.domain.errors import ConfigError

WATCHLIST = """
[[watchlist]]
handle = "@test_channel_1"
name = "Test streamer 1"

[[watchlist]]
handle = "@test_channel_2"
name = "Test streamer 2"
"""


def example_config(tmp_path: Path) -> Path:
    text = resources.files("vicecut.bootstrap").joinpath("config.example.toml").read_text("utf-8")
    path = tmp_path / "config.toml"
    # TOML literal string ('...'): Windows paths contain backslashes ("C:\Users" is not an escape)
    data_dir = f"data_dir = '{tmp_path / 'data'}'"
    path.write_text(text.replace('data_dir = "data"', data_dir) + WATCHLIST, encoding="utf-8")
    return path


def test_example_config_is_valid_and_wires_core_services(tmp_path: Path) -> None:
    config = load_config(example_config(tmp_path))
    assert config.publish.mode == "dry_run"
    container = Container(config)
    assert len(container.watchlist) == 2
    assert container.publish_service is not None
    assert container.detector is not None
    assert container.collector is not None


def test_unknown_keys_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_text("[publish]\nmodee = 'browser'\n")
    with pytest.raises(ConfigError):
        load_config(path)


def test_init_creates_dirs_and_database(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = example_config(tmp_path)
    assert main(["-c", str(config), "init"]) == 0
    assert (tmp_path / "data" / "vicecut.db").exists()
    assert main(["-c", str(config), "status"]) == 0
    assert "moments" in capsys.readouterr().out


def test_parser_knows_every_command() -> None:
    parser = build_parser()
    for argv in (
        ["run"],
        ["discover"],
        ["scan-vod", "https://youtu.be/x"],
        ["publish"],
        ["queue"],
        ["approve", "p1"],
        ["status"],
        ["tiktok-login", "a"],
        ["tiktok-auth", "a"],
        ["init"],
    ):
        assert parser.parse_args(argv).handler is not None


def test_version_prints_the_installed_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        build_parser().parse_args(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip().endswith(__version__)


def test_studio_imports_the_config_watchlist_and_the_engine_watches_the_database(
    tmp_path: Path,
) -> None:
    container = Container(load_config(example_config(tmp_path)))
    adapters = RealStudioAdapters(container)
    studio = build_studio(adapters, demo=False, spa_dir=tmp_path)
    try:
        followed = adapters.channel_repository.followed()
        assert [c.handle for c in followed] == [c.handle for c in container.watchlist]
        adapters._build_engine()  # what the engine thread does on start
        assert container.watchlist_source is adapters.channel_repository
    finally:
        studio.shutdown()
