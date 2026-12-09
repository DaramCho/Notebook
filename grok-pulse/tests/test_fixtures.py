from __future__ import annotations

from grok_pulse.fixtures import load_fixture_response, topic_slug
from grok_pulse.parse import parse_response


def test_slug_matches_hand_written_fixtures() -> None:
    assert topic_slug("AI agents") == "ai-agents"
    assert topic_slug("HBM memory") == "hbm-memory"
    assert topic_slug("---") == "topic"


def test_unknown_topic_uses_the_generic_fixture() -> None:
    topic = 'Say "hello"'
    parsed = parse_response(load_fixture_response(topic), topic=topic)
    assert topic in parsed.headline
    assert topic in parsed.summary
    assert parsed.x_discussion.sentiment == "neutral"
    assert parsed.sources[0].url == "https://example.com/grok-pulse/demo"
    assert any(source.kind == "x" for source in parsed.sources)


def test_known_topic_is_not_the_generic_fixture() -> None:
    parsed = parse_response(load_fixture_response("hbm memory"), topic="HBM memory")
    assert parsed.headline.startswith("HBM stays")
    assert "Demo fixture" not in parsed.summary
