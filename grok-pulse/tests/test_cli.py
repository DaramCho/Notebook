from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
import respx
from typer.testing import CliRunner

from grok_pulse import __version__
from grok_pulse.cli import app

ROOT = Path(__file__).resolve().parents[1]
runner = CliRunner()
# Typer's rich help highlighter styles each dash, so "--topic" is not contiguous
# when color is on. GitHub Actions sets that (typer forces a terminal when
# GITHUB_ACTIONS is set). Compare the text with the color codes removed.
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def combined(result) -> str:
    text = (result.output or "") + (getattr(result, "stderr", None) or "")
    return _ANSI.sub("", text)


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.delenv("GROK_PULSE_MODEL", raising=False)
    monkeypatch.delenv("XAI_MODEL", raising=False)


def test_help_and_version() -> None:
    for args in (["--help"], ["-h"]):
        result = runner.invoke(app, args)
        assert result.exit_code == 0
        text = combined(result)
        assert "--topic" in text
        assert "--dry-run" in text
        assert "--mock" in text
        assert "XAI_API_KEY" in text
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert combined(result).strip() == f"grok-pulse {__version__}"


def test_dry_run_writes_both_files_without_http(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args, **kwargs):
        raise AssertionError("dry-run must not construct an HTTP client")

    monkeypatch.setattr("grok_pulse.run.XAIClient", boom)
    monkeypatch.setenv("XAI_API_KEY", "should-not-be-used")
    result = runner.invoke(
        app,
        [
            "--dry-run",
            "--topic",
            "AI agents",
            "--topic",
            "HBM memory",
            "--date",
            "2026-12-08",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert result.exit_code == 0, combined(result)
    text = combined(result)
    assert "Dry run:" in text
    assert "traces, budgets" in text
    assert "HBM stays on the critical path" in text
    markdown = (tmp_path / "2026-12-08.md").read_text(encoding="utf-8")
    document = json.loads((tmp_path / "2026-12-08.json").read_text(encoding="utf-8"))
    assert "demo data" in markdown
    assert document["mode"] == "dry-run"
    assert document["model"] == "grok-4.7"
    assert [topic["topic"] for topic in document["topics"]] == ["AI agents", "HBM memory"]


def test_mock_and_demo_notices(tmp_path: Path) -> None:
    mock = runner.invoke(
        app,
        [
            "--mock",
            "--topic",
            "Quantum networking",
            "--date",
            "2026-12-08",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert mock.exit_code == 0, combined(mock)
    assert "Mock run:" in combined(mock)
    document = json.loads((tmp_path / "2026-12-08.json").read_text(encoding="utf-8"))
    assert document["mode"] == "mock"
    assert "Quantum networking" in document["topics"][0]["headline"]

    demo_dir = tmp_path / "demo"
    demo = runner.invoke(
        app,
        ["--topic", "AI agents", "--date", "2026-12-08", "--output-dir", str(demo_dir)],
    )
    assert demo.exit_code == 0, combined(demo)
    assert "No XAI_API_KEY set" in combined(demo)
    demo_doc = json.loads((demo_dir / "2026-12-08.json").read_text(encoding="utf-8"))
    assert demo_doc["mode"] == "demo"


def test_require_key_and_usage_errors(tmp_path: Path) -> None:
    missing_key = runner.invoke(app, ["--require-key", "--topic", "AI agents"])
    assert missing_key.exit_code == 2
    assert "XAI_API_KEY" in combined(missing_key)

    missing_topic = runner.invoke(app, ["--dry-run"])
    assert missing_topic.exit_code == 2
    assert "--topic" in combined(missing_topic)

    bad_date = runner.invoke(app, ["--dry-run", "--topic", "AI agents", "--date", "12/08/2026"])
    assert bad_date.exit_code == 2
    assert "YYYY-MM-DD" in combined(bad_date)

    bad_format = runner.invoke(
        app,
        ["--dry-run", "--topic", "AI agents", "--format", "pdf", "--output-dir", str(tmp_path)],
    )
    assert bad_format.exit_code == 2


def test_config_file_and_format_flag(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--dry-run",
            "--config",
            str(ROOT / "examples" / "pulse.toml"),
            "--date",
            "2026-12-08",
            "--format",
            "json",
            "--output-dir",
            str(tmp_path),
            "--keyword",
            "packaging",
        ],
    )
    assert result.exit_code == 0, combined(result)
    assert (tmp_path / "2026-12-08.json").is_file()
    assert not (tmp_path / "2026-12-08.md").exists()
    document = json.loads((tmp_path / "2026-12-08.json").read_text(encoding="utf-8"))
    assert document["lookback_days"] == 2
    assert [topic["topic"] for topic in document["topics"]] == ["AI agents", "HBM memory"]


def test_model_flag_beats_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROK_PULSE_MODEL", "grok-from-env")
    result = runner.invoke(
        app,
        [
            "--dry-run",
            "--topic",
            "AI agents",
            "--model",
            "grok-4.5",
            "--date",
            "2026-12-08",
            "--format",
            "md",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert result.exit_code == 0, combined(result)
    text = (tmp_path / "2026-12-08.md").read_text(encoding="utf-8")
    assert "grok-4.5" in text
    assert "grok-from-env" not in text


@respx.mock
def test_live_run_writes_a_briefing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fixture = json.loads(
        (ROOT / "src" / "grok_pulse" / "fixtures" / "ai-agents.json").read_text(encoding="utf-8")
    )
    route = respx.post("https://api.x.ai/v1/responses").mock(
        return_value=httpx.Response(200, json=fixture)
    )
    monkeypatch.setenv("XAI_API_KEY", "xai-test-key")
    result = runner.invoke(
        app,
        [
            "--topic",
            "AI agents",
            "--date",
            "2026-12-08",
            "--output-dir",
            str(tmp_path),
            "--timeout",
            "5",
        ],
    )
    assert result.exit_code == 0, combined(result)
    assert route.call_count == 1
    assert "Bearer xai-test-key" == route.calls[0].request.headers["Authorization"]
    document = json.loads((tmp_path / "2026-12-08.json").read_text(encoding="utf-8"))
    assert document["mode"] == "live"
    assert document["notice"] is None
    assert "demo data" not in combined(result)


@respx.mock
def test_live_http_error_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    route = respx.post("https://api.x.ai/v1/responses").mock(
        return_value=httpx.Response(401, json={"error": {"message": "Incorrect API key"}})
    )
    monkeypatch.setenv("XAI_API_KEY", "xai-test-key")
    result = runner.invoke(
        app,
        ["--topic", "AI agents", "--output-dir", str(tmp_path), "--timeout", "5"],
    )
    assert result.exit_code == 1
    assert "401" in combined(result)
    assert "Incorrect API key" in combined(result)
    assert route.call_count == 1
    assert not list(tmp_path.iterdir())


def test_module_entrypoint_dry_run(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("XAI_API_KEY", None)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "grok_pulse",
            "--dry-run",
            "--topic",
            "AI agents",
            "--date",
            "2026-12-08",
            "--format",
            "md",
            "--output-dir",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert "Dry run:" in result.stdout
    assert (tmp_path / "2026-12-08.md").is_file()
