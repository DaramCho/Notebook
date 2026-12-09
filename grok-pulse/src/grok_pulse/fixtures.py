"""Bundled Responses API payloads for dry-run, mock, and demo mode."""

from __future__ import annotations

import json
import re
from importlib.resources import files

from grok_pulse.errors import ParseError

_SLUG = re.compile(r"[^a-z0-9]+")


def topic_slug(name: str) -> str:
    slug = _SLUG.sub("-", name.lower()).strip("-")
    return slug[:80] or "topic"


def load_fixture_response(topic: str) -> dict[str, object]:
    """Return a realistic API payload for ``topic`` without touching the network.

    Known topics (``ai-agents``, ``hbm-memory``) use a hand-written fixture.
    Every other topic uses ``generic.json``. The ``{{topic}}`` marker is
    replaced after the file is parsed, with JSON-string escaping, so a topic
    name that contains quotes still produces a valid model payload.
    """
    raw = _read(f"{topic_slug(topic)}.json")
    generic = raw is None
    if raw is None:
        raw = _read("generic.json")
        if raw is None:
            raise ParseError("Bundled fixtures are missing from the installation.")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ParseError(f"Bundled fixture for {topic!r} is not valid JSON.") from exc
    if not isinstance(payload, dict):
        raise ParseError(f"Bundled fixture for {topic!r} is not a JSON object.")
    if generic:
        _replace_topic(payload, json.dumps(topic)[1:-1])
    return payload


def _replace_topic(value: object, escaped_topic: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, str):
                value[key] = item.replace("{{topic}}", escaped_topic)
            else:
                _replace_topic(item, escaped_topic)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            if isinstance(item, str):
                value[index] = item.replace("{{topic}}", escaped_topic)
            else:
                _replace_topic(item, escaped_topic)


def _read(name: str) -> str | None:
    resource = files("grok_pulse").joinpath("fixtures", name)
    if not resource.is_file():
        return None
    return resource.read_text(encoding="utf-8")
