from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from grok_pulse.config import (
    load_file_config,
    resolve_model,
    resolve_run,
)
from grok_pulse.errors import ConfigError

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 12, 8)


def _resolve(**overrides: object):
    base: dict[str, object] = {
        "cli_topics": ["AI agents"],
        "cli_handles": None,
        "cli_keywords": None,
        "config": None,
        "lookback_days": None,
        "output_dir": None,
        "output_format": None,
        "model": None,
        "as_of": AS_OF,
        "timeout": None,
        "mode": "dry-run",
        "api_key": None,
    }
    base.update(overrides)
    return resolve_run(**base)  # type: ignore[arg-type]


def test_example_toml_and_yaml_agree() -> None:
    toml_config = load_file_config(ROOT / "examples" / "pulse.toml")
    yaml_config = load_file_config(ROOT / "examples" / "pulse.yaml")
    assert toml_config.model == yaml_config.model == "grok-4.7"
    assert toml_config.lookback_days == yaml_config.lookback_days == 2
    assert [topic.name for topic in toml_config.topics] == ["AI agents", "HBM memory"]
    assert [topic.name for topic in yaml_config.topics] == ["AI agents", "HBM memory"]
    assert toml_config.topics[0].x_handles == ("OpenAI", "github")
    assert toml_config.topics[0].keywords == ("agent framework", "MCP")
    # The HBM topic omits handles, so it inherits the top-level list.
    assert toml_config.topics[1].x_handles == ("OpenAI",)
    assert yaml_config.topics[1].x_handles == ("OpenAI",)
    # It sets its own keywords, so it does not inherit "agents".
    assert toml_config.topics[1].keywords == ("HBM3E", "SK hynix")
    assert yaml_config.topics[1].keywords == ("HBM3E", "SK hynix")


def test_string_topics_inherit_globals(tmp_path: Path) -> None:
    path = tmp_path / "pulse.toml"
    path.write_text(
        'x_handles = ["nvidia"]\nkeywords = ["memory"]\ntopics = ["HBM memory", "AI agents"]\n',
        encoding="utf-8",
    )
    loaded = load_file_config(path)
    assert loaded.topics[0].x_handles == ("nvidia",)
    assert loaded.topics[1].keywords == ("memory",)


def test_topic_handles_replace_globals_instead_of_merging(tmp_path: Path) -> None:
    path = tmp_path / "pulse.yaml"
    path.write_text(
        "x_handles: [openai]\ntopics:\n  - name: Chips\n    x_handles: [nvidia]\n",
        encoding="utf-8",
    )
    loaded = load_file_config(path)
    assert loaded.topics[0].x_handles == ("nvidia",)


def test_cli_topics_ignore_config_topic_list(tmp_path: Path) -> None:
    loaded = load_file_config(ROOT / "examples" / "pulse.toml")
    run = _resolve(cli_topics=["Quantum networking"], config=loaded)
    assert [topic.name for topic in run.topics] == ["Quantum networking"]
    assert run.topics[0].x_handles == ()
    assert run.lookback_days == 2


def test_cli_handles_are_appended_to_config_topics() -> None:
    loaded = load_file_config(ROOT / "examples" / "pulse.toml")
    run = _resolve(cli_topics=None, cli_handles=["@nvidia", "nvidia"], config=loaded)
    assert run.topics[0].x_handles == ("OpenAI", "github", "nvidia")
    assert run.topics[1].x_handles == ("OpenAI", "nvidia")


def test_cli_overrides_scalars() -> None:
    loaded = load_file_config(ROOT / "examples" / "pulse.toml")
    run = _resolve(
        config=loaded,
        lookback_days=4,
        output_format="json",
        output_dir=Path("out"),
        timeout=12,
        model="grok-4.5",
        api_key="  secret  ",
    )
    assert run.lookback_days == 4
    assert run.formats == ("json",)
    assert run.output_dir == Path("out")
    assert run.timeout == 12
    assert run.model == "grok-4.5"
    assert run.api_key == "secret"


def test_format_aliases_and_defaults() -> None:
    run = _resolve(output_format="markdown")
    assert run.formats == ("md",)
    run = _resolve()
    assert run.formats == ("md", "json")
    assert run.output_dir == Path("briefings")
    assert run.lookback_days == 1
    assert run.model == "grok-4.7"
    assert run.timeout == 90


def test_model_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROK_PULSE_MODEL", raising=False)
    monkeypatch.delenv("XAI_MODEL", raising=False)
    assert resolve_model(None, None) == "grok-4.7"
    assert resolve_model(None, "from-config") == "from-config"
    monkeypatch.setenv("XAI_MODEL", "from-xai")
    assert resolve_model(None, "from-config") == "from-xai"
    monkeypatch.setenv("GROK_PULSE_MODEL", "from-grok-pulse")
    assert resolve_model(None, "from-config") == "from-grok-pulse"
    assert resolve_model("from-flag", "from-config") == "from-flag"


def test_rejects_bad_config(tmp_path: Path) -> None:
    missing = tmp_path / "nope.toml"
    with pytest.raises(ConfigError, match="not found"):
        load_file_config(missing)

    bad_suffix = tmp_path / "pulse.txt"
    bad_suffix.write_text("topics = []\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="Unsupported"):
        load_file_config(bad_suffix)

    broken = tmp_path / "broken.toml"
    broken.write_text("topics = [\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="TOML"):
        load_file_config(broken)

    broken_yaml = tmp_path / "broken.yaml"
    broken_yaml.write_text(":\n  - :\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="YAML"):
        load_file_config(broken_yaml)

    unknown = tmp_path / "unknown.toml"
    unknown.write_text('colour = "blue"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="Unknown config key"):
        load_file_config(unknown)

    both_names = tmp_path / "both.yaml"
    both_names.write_text("topics:\n  - name: A\n    topic: B\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="both name and topic"):
        load_file_config(both_names)


def test_rejects_bad_values(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="at least one"):
        _resolve(cli_topics=None)

    with pytest.raises(ConfigError, match="lookback_days"):
        _resolve(lookback_days=0)
    with pytest.raises(ConfigError, match="lookback_days"):
        _resolve(lookback_days=91)

    with pytest.raises(ConfigError, match="timeout"):
        _resolve(timeout=0.5)

    with pytest.raises(ConfigError, match="Invalid X handle"):
        _resolve(cli_handles=["has space"])
    with pytest.raises(ConfigError, match="15"):
        _resolve(cli_handles=["a" * 16])

    too_many = tmp_path / "handles.toml"
    handles = ", ".join(f'"h{i}"' for i in range(21))
    too_many.write_text(f"x_handles = [{handles}]\ntopics = ['Chips']\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="20"):
        load_file_config(too_many)

    with pytest.raises(ConfigError, match="empty"):
        _resolve(cli_topics=["   "])
    with pytest.raises(ConfigError, match="model"):
        _resolve(model="grok 4")


def test_bool_is_not_an_integer(tmp_path: Path) -> None:
    path = tmp_path / "bool.yaml"
    path.write_text("lookback_days: true\ntopics: [Chips]\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="integer"):
        load_file_config(path)


def test_empty_yaml_is_a_mapping(tmp_path: Path) -> None:
    path = tmp_path / "empty.yaml"
    path.write_text("\n", encoding="utf-8")
    loaded = load_file_config(path)
    assert loaded.topics == ()
    assert loaded.has_topics is False
