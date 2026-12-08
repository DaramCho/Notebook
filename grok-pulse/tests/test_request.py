from __future__ import annotations

import json
from datetime import date

from grok_pulse.config import TopicSpec
from grok_pulse.prompt import SYSTEM_PROMPT, build_payload, build_tools, search_window, user_prompt

AS_OF = date(2026, 12, 8)


def test_search_window_includes_the_as_of_date() -> None:
    start, end = search_window(AS_OF, 1)
    assert start.isoformat() == "2026-12-08"
    assert end.isoformat() == "2026-12-09"
    start, end = search_window(AS_OF, 7)
    assert start.isoformat() == "2026-12-02"
    assert end.isoformat() == "2026-12-09"


def test_tools_use_web_search_and_x_search() -> None:
    topic = TopicSpec(name="AI agents", x_handles=("OpenAI", "github"), keywords=("MCP",))
    tools = build_tools(topic, as_of=AS_OF, lookback_days=1)
    assert tools[0] == {"type": "web_search"}
    assert "from_date" not in tools[0]
    assert tools[1]["type"] == "x_search"
    assert tools[1]["from_date"] == "2026-12-08"
    assert tools[1]["to_date"] == "2026-12-09"
    assert tools[1]["allowed_x_handles"] == ["OpenAI", "github"]
    assert "excluded_x_handles" not in tools[1]


def test_handles_are_omitted_when_absent() -> None:
    topic = TopicSpec(name="HBM memory")
    tools = build_tools(topic, as_of=AS_OF, lookback_days=2)
    assert "allowed_x_handles" not in tools[1]
    assert tools[1]["from_date"] == "2026-12-07"


def test_payload_matches_the_responses_api() -> None:
    topic = TopicSpec(name="AI agents", x_handles=("OpenAI",), keywords=("MCP", "traces"))
    payload = build_payload(topic, model="grok-4.7", as_of=AS_OF, lookback_days=1)
    assert set(payload) == {"model", "input", "tools", "max_output_tokens"}
    assert payload["model"] == "grok-4.7"
    assert "search_parameters" not in payload
    assert payload["input"][0] == {"role": "system", "content": SYSTEM_PROMPT}
    prompt = payload["input"][1]["content"]
    assert isinstance(prompt, str)
    assert "Topic: AI agents" in prompt
    assert "MCP" in prompt
    assert "traces" in prompt
    assert "@OpenAI" in prompt
    assert "2026-12-08" in prompt
    encoded = json.dumps(payload)
    assert "search_parameters" not in encoded
    assert "/chat/completions" not in encoded


def test_prompt_says_when_there_are_no_handles() -> None:
    text = user_prompt(TopicSpec(name="Grid storage"), as_of=AS_OF, lookback_days=1)
    assert "X handles to weigh: (none)" in text
    assert "Keywords to include in searches: (none)" in text
