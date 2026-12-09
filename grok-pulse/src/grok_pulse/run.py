"""Build a briefing from the API or from bundled fixtures."""

from __future__ import annotations

from datetime import datetime, timezone

from grok_pulse.client import XAIClient
from grok_pulse.config import RunConfig
from grok_pulse.fixtures import load_fixture_response
from grok_pulse.models import OFFLINE_NOTICE, SCHEMA_VERSION, Briefing
from grok_pulse.parse import parse_response


def generate(
    config: RunConfig,
    *,
    client: XAIClient | None = None,
    generated_at: datetime | None = None,
) -> Briefing:
    """Research every topic and return one daily briefing.

    Offline modes (``dry-run``, ``mock``, ``demo``) never construct an HTTP client.
    """
    stamped = generated_at or datetime.now(timezone.utc)
    if stamped.tzinfo is None:
        stamped = stamped.replace(tzinfo=timezone.utc)
    topics = []
    for topic in config.topics:
        if config.mode == "live":
            if client is None:
                client = XAIClient(
                    config.api_key,
                    timeout=config.timeout,
                    max_attempts=config.max_attempts,
                )
            payload = client.research(
                topic,
                model=config.model,
                as_of=config.as_of,
                lookback_days=config.lookback_days,
            )
        else:
            payload = load_fixture_response(topic.name)
        topics.append(parse_response(payload, topic=topic.name))
    return Briefing(
        schema_version=SCHEMA_VERSION,
        generated_at=stamped,
        as_of=config.as_of,
        model=config.model,
        mode=config.mode,
        lookback_days=config.lookback_days,
        notice=None if config.mode == "live" else OFFLINE_NOTICE,
        topics=tuple(topics),
    )
