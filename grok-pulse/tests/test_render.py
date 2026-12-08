from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from rich.console import Console

from grok_pulse.config import RunConfig, TopicSpec
from grok_pulse.models import DEFAULT_MODEL, SCHEMA_VERSION, briefing_to_dict
from grok_pulse.render import render_json, render_markdown, render_terminal, write_outputs
from grok_pulse.run import generate

ROOT = Path(__file__).resolve().parents[1]
AS_OF = date(2026, 12, 8)
GENERATED = datetime(2026, 12, 8, 15, 30, tzinfo=timezone.utc)


def _briefing(mode: str = "dry-run"):
    config = RunConfig(
        topics=(
            TopicSpec(name="AI agents"),
            TopicSpec(name="HBM memory"),
        ),
        model=DEFAULT_MODEL,
        lookback_days=1,
        output_dir=Path("briefings"),
        formats=("md", "json"),
        as_of=AS_OF,
        timeout=5,
        mode=mode,
        api_key=None,
    )
    return generate(config, generated_at=GENERATED)


def test_markdown_has_the_briefing_sections() -> None:
    briefing = _briefing()
    text = render_markdown(briefing)
    assert text.startswith("# Grok Pulse — 2026-12-08\n")
    assert "Mode: `dry-run`" in text
    assert "Generated: 2026-12-08T15:30:00Z" in text
    assert "demo data, not a live briefing" in text
    assert "## AI agents" in text
    assert "## HBM memory" in text
    assert "### Key developments" in text
    assert "### X discussion" in text
    assert "Sentiment: **mixed**" in text
    assert "### Market signals" in text
    assert "### Sources" in text
    assert "https://x.com/OpenAI/status/1861000000000000001" in text
    assert "(x)" in text
    assert "(web)" in text
    assert text.endswith("\n")


def test_json_matches_the_documented_schema() -> None:
    document = json.loads(render_json(_briefing()))
    schema = json.loads((ROOT / "schema" / "briefing.schema.json").read_text(encoding="utf-8"))
    assert_schema(document, schema, schema)
    assert document["schema_version"] == SCHEMA_VERSION
    assert document["notice"]
    assert document["topics"][0]["topic"] == "AI agents"
    assert document["topics"][1]["headline"].startswith("HBM stays")


def test_live_briefing_has_a_null_notice(monkeypatch) -> None:
    class FakeClient:
        def research(self, topic, **kwargs):
            from grok_pulse.fixtures import load_fixture_response

            return load_fixture_response(topic.name)

    monkeypatch.setattr("grok_pulse.run.XAIClient", lambda *args, **kwargs: FakeClient())
    config = RunConfig(
        topics=(TopicSpec(name="AI agents"),),
        model="grok-4.7",
        lookback_days=1,
        output_dir=Path("briefings"),
        formats=("json",),
        as_of=AS_OF,
        timeout=5,
        mode="live",
        api_key="test-key",
    )
    briefing = generate(config, generated_at=GENERATED)
    assert briefing.notice is None
    assert briefing_to_dict(briefing)["notice"] is None
    assert "demo data" not in render_markdown(briefing)


def test_terminal_summary_and_writers(tmp_path: Path) -> None:
    briefing = _briefing()
    console = Console(record=True, width=88, force_terminal=False, highlight=False)
    render_terminal(briefing, console)
    text = console.export_text()
    assert "Grok Pulse" in text
    assert "AI agents" in text
    assert "X sentiment: mixed" in text
    assert "HBM stays on the critical path" in text

    written = write_outputs(briefing, tmp_path, ("md",))
    assert [path.name for path in written] == ["2026-12-08.md"]
    assert not (tmp_path / "2026-12-08.json").exists()
    written = write_outputs(briefing, tmp_path, ("md", "json"))
    assert (tmp_path / "2026-12-08.json").exists()
    assert len(written) == 2


def test_offline_generate_does_not_construct_a_client(monkeypatch) -> None:
    def boom(*args, **kwargs):
        raise AssertionError("HTTP client should not be constructed")

    monkeypatch.setattr("grok_pulse.run.XAIClient", boom)
    briefing = _briefing("mock")
    assert briefing.mode == "mock"
    assert briefing.notice


def assert_schema(instance: object, schema: dict, root: dict) -> None:
    if "$ref" in schema:
        target: object = root
        for part in schema["$ref"][2:].split("/"):
            assert isinstance(target, dict)
            target = target[part]
        assert isinstance(target, dict)
        schema = target
    if "const" in schema:
        assert instance == schema["const"]
    if "enum" in schema:
        assert instance in schema["enum"]
    declared = schema.get("type")
    if isinstance(declared, list):
        assert any(_is_type(instance, item) for item in declared)
        if instance is None:
            return
        declared = next(item for item in declared if item != "null")
    if declared == "object":
        assert isinstance(instance, dict)
        for key in schema.get("required", []):
            assert key in instance
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            assert set(instance) <= set(properties)
        for key, value in instance.items():
            if key in properties:
                assert_schema(value, properties[key], root)
    elif declared == "array":
        assert isinstance(instance, list)
        for item in instance:
            assert_schema(item, schema.get("items", {}), root)
    elif declared == "string":
        assert isinstance(instance, str)
    elif declared == "integer":
        assert isinstance(instance, int) and not isinstance(instance, bool)


def _is_type(instance: object, name: str) -> bool:
    if name == "null":
        return instance is None
    if name == "string":
        return isinstance(instance, str)
    if name == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if name == "object":
        return isinstance(instance, dict)
    if name == "array":
        return isinstance(instance, list)
    return False
