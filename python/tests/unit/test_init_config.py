import tomllib

from vicecut.bootstrap.init_config import LLM_BASE_URL_ENV, ensure_config, initial_config


def test_the_example_is_used_as_it_is_by_default() -> None:
    config = tomllib.loads(initial_config({}))
    assert config["judge"]["base_url"] == "http://localhost:11434/v1"


def test_the_environment_can_point_the_judge_at_another_ollama() -> None:
    config = tomllib.loads(initial_config({LLM_BASE_URL_ENV: " http://ollama:11434/v1 "}))
    assert config["judge"]["base_url"] == "http://ollama:11434/v1"


def test_values_that_could_break_the_toml_are_ignored() -> None:
    for bad in ('http://x"\n[evil]', "a\nb"):
        config = tomllib.loads(initial_config({LLM_BASE_URL_ENV: bad}))
        assert config["judge"]["base_url"] == "http://localhost:11434/v1"
        assert "evil" not in config


def test_ensure_config_creates_the_file_once(tmp_path):

    target = tmp_path / "nested" / "config.toml"
    assert ensure_config(target, {}) is True
    created = target.read_text(encoding="utf-8")
    target.write_text(created + "# my edit\n", encoding="utf-8")
    assert ensure_config(target, {}) is False  # never overwrites
    assert target.read_text(encoding="utf-8").endswith("# my edit\n")
