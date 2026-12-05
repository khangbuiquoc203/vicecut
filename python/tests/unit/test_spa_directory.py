from pathlib import Path

from vicecut.bootstrap.factories import demo_media
from vicecut.bootstrap.spa import SOURCE_TREE, spa_directory


def built(path: Path) -> Path:
    path.mkdir(parents=True)
    (path / "index.html").write_text("<html></html>", encoding="utf-8")
    return path


def test_prefers_the_build_embedded_in_the_package(tmp_path: Path) -> None:
    embedded, source = built(tmp_path / "_spa"), built(tmp_path / "dist")
    assert spa_directory(embedded, source) == embedded


def test_falls_back_to_the_checkout_build(tmp_path: Path) -> None:
    source = built(tmp_path / "dist")
    assert spa_directory(tmp_path / "_spa", source) == source


def test_an_empty_embedded_folder_does_not_count(tmp_path: Path) -> None:
    (tmp_path / "_spa").mkdir()
    source = built(tmp_path / "dist")
    assert spa_directory(tmp_path / "_spa", source) == source


def test_returns_the_checkout_path_even_when_nothing_is_built(tmp_path: Path) -> None:
    assert spa_directory(tmp_path / "_spa", tmp_path / "dist") == tmp_path / "dist"


def test_in_a_checkout_the_source_tree_is_the_web_app_next_to_python() -> None:
    assert (SOURCE_TREE.parent / "package.json").is_file(), SOURCE_TREE
    assert demo_media._FONT.is_file(), demo_media._FONT
