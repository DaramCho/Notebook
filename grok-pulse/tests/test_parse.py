from __future__ import annotations

import json

import pytest

from grok_pulse.errors import ParseError
from grok_pulse.fixtures import load_fixture_response
from grok_pulse.parse import parse_response, source_kind

MODEL = {
    "headline": "A headline",
    "summary": "A short summary of the day.",
    "key_developments": [{"title": "First", "detail": "Something happened."}],
    "x_discussion": {
        "sentiment": "Mixed",
        "summary": "People are unsure.",
        "notable_posts": [
            {
                "author": "analyst",
                "text": "Watching this closely.",
                "url": "https://x.com/analyst/status/1",
            }
        ],
    },
    "market_signals": [{"signal": "Firm prices", "detail": "Sellers held quotes."}],
    "extra": True,
}


def envelope(
    text: str, citations: list[object] | None = None, annotations: list[object] | None = None
):
    return {
        "citations": citations or [],
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": text,
                        "annotations": annotations or [],
                    }
                ],
            }
        ],
    }


def test_parses_json_and_classifies_citations() -> None:
    payload = envelope(
        json.dumps(MODEL),
        citations=[
            "https://openai.com/index/agent-runtime-traces",
            "https://x.com/OpenAI/status/10",
            "not-a-url",
            {"url": "https://www.reuters.com/technology/story", "title": "Reuters story"},
        ],
        annotations=[
            {
                "type": "url_citation",
                "url": "https://openai.com/index/agent-runtime-traces",
                "title": "Agent runtime traces",
            },
            {
                "type": "url_citation",
                "url": "https://twitter.com/github/status/3",
                "title": "2",
            },
        ],
    )
    parsed = parse_response(payload, topic="AI agents")
    assert parsed.topic == "AI agents"
    assert parsed.headline == "A headline"
    assert parsed.x_discussion.sentiment == "mixed"
    assert parsed.x_discussion.notable_posts[0].author == "@analyst"
    urls = [source.url for source in parsed.sources]
    assert urls[0] == "https://openai.com/index/agent-runtime-traces"
    assert parsed.sources[0].title == "Agent runtime traces"
    assert parsed.sources[0].kind == "web"
    assert "not-a-url" not in urls
    assert urls.count("https://openai.com/index/agent-runtime-traces") == 1
    by_url = {source.url: source for source in parsed.sources}
    assert by_url["https://x.com/OpenAI/status/10"].kind == "x"
    assert by_url["https://twitter.com/github/status/3"].kind == "x"
    assert by_url["https://twitter.com/github/status/3"].title == "twitter.com"
    assert by_url["https://www.reuters.com/technology/story"].title == "Reuters story"
    assert by_url["https://x.com/analyst/status/1"].kind == "x"


def test_strips_markdown_fences_and_leading_prose() -> None:
    text = "Here is the briefing:\n```json\n" + json.dumps(MODEL) + "\n```\n"
    parsed = parse_response(envelope(text), topic="Chips")
    assert parsed.headline == "A headline"

    prose = "Sure.\n" + json.dumps(MODEL) + "\nThanks."
    parsed = parse_response(envelope(prose), topic="Chips")
    assert parsed.summary.startswith("A short summary")


def test_accepts_output_text_and_chat_completions_shapes() -> None:
    direct = {"output_text": json.dumps(MODEL)}
    assert parse_response(direct, topic="T").headline == "A headline"
    chat = {"choices": [{"message": {"role": "assistant", "content": json.dumps(MODEL)}}]}
    assert parse_response(chat, topic="T").key_developments[0].title == "First"


def test_merges_model_sources() -> None:
    body = dict(MODEL)
    body["sources"] = [
        "https://example.com/a",
        {"url": "https://example.com/b"},
        "notaurl",
    ]
    parsed = parse_response(envelope(json.dumps(body)), topic="T")
    urls = [source.url for source in parsed.sources]
    assert "https://example.com/a" in urls
    assert "https://example.com/b" in urls


def test_rejects_bad_model_output() -> None:
    with pytest.raises(ParseError, match="output text"):
        parse_response({"output": []}, topic="T")
    with pytest.raises(ParseError, match="JSON object"):
        parse_response(envelope("not json"), topic="T")
    with pytest.raises(ParseError, match="must be an object"):
        parse_response(envelope("[1, 2]"), topic="T")
    with pytest.raises(ParseError, match="headline"):
        parse_response(envelope(json.dumps({"summary": "only"})), topic="T")
    with pytest.raises(ParseError, match="key_developments"):
        parse_response(
            envelope(json.dumps({**MODEL, "key_developments": "nope"})),
            topic="T",
        )
    with pytest.raises(ParseError, match="url"):
        bad = json.loads(json.dumps(MODEL))
        bad["x_discussion"]["notable_posts"][0]["url"] = "ftp://files.example/x"
        parse_response(envelope(json.dumps(bad)), topic="T")


def test_bundled_ai_agents_fixture() -> None:
    parsed = parse_response(load_fixture_response("AI agents"), topic="AI agents")
    assert "traces, budgets" in parsed.headline
    kinds = {source.kind for source in parsed.sources}
    assert kinds == {"web", "x"}
    titles = {source.url: source.title for source in parsed.sources}
    assert titles["https://openai.com/index/agent-runtime-traces"] == "Agent runtime traces"
    assert "MCP specification" in titles.values()
    assert all(source.url.startswith("http") for source in parsed.sources)


def test_source_kind_hosts() -> None:
    assert source_kind("https://x.com/a/status/1") == "x"
    assert source_kind("https://mobile.twitter.com/a/status/1") == "x"
    assert source_kind("https://www.example.com/a") == "web"
