"""Briefing records and the JSON document written to disk."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone

SCHEMA_VERSION = "1"

# Docs checked December 2026: "For everything else, including code, use Grok 4.7."
# https://docs.x.ai/developers/models
DEFAULT_MODEL = "grok-4.7"
DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_LOOKBACK_DAYS = 1
DEFAULT_TIMEOUT_SECONDS = 90.0
MAX_ATTEMPTS = 3

OFFLINE_NOTICE = (
    "Generated from bundled fixtures without calling the xAI API or the network. "
    "This is demo data, not a live briefing."
)


@dataclass(frozen=True)
class Development:
    title: str
    detail: str


@dataclass(frozen=True)
class Post:
    author: str
    text: str
    url: str


@dataclass(frozen=True)
class Discussion:
    sentiment: str
    summary: str
    notable_posts: tuple[Post, ...]


@dataclass(frozen=True)
class MarketSignal:
    signal: str
    detail: str


@dataclass(frozen=True)
class Source:
    url: str
    title: str
    kind: str


@dataclass(frozen=True)
class TopicBriefing:
    topic: str
    headline: str
    summary: str
    key_developments: tuple[Development, ...]
    x_discussion: Discussion
    market_signals: tuple[MarketSignal, ...]
    sources: tuple[Source, ...]


@dataclass(frozen=True)
class Briefing:
    schema_version: str
    generated_at: datetime
    as_of: date
    model: str
    mode: str
    lookback_days: int
    notice: str | None
    topics: tuple[TopicBriefing, ...]


def format_timestamp(value: datetime) -> str:
    """Format a UTC timestamp as ``YYYY-MM-DDTHH:MM:SSZ``."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    value = value.astimezone(timezone.utc).replace(microsecond=0)
    return value.isoformat().replace("+00:00", "Z")


def briefing_to_dict(briefing: Briefing) -> dict[str, object]:
    """Serialize a briefing to the documented JSON schema."""
    return {
        "schema_version": briefing.schema_version,
        "generated_at": format_timestamp(briefing.generated_at),
        "as_of": briefing.as_of.isoformat(),
        "model": briefing.model,
        "mode": briefing.mode,
        "lookback_days": briefing.lookback_days,
        "notice": briefing.notice,
        "topics": [_topic_to_dict(topic) for topic in briefing.topics],
    }


def _topic_to_dict(topic: TopicBriefing) -> dict[str, object]:
    return {
        "topic": topic.topic,
        "headline": topic.headline,
        "summary": topic.summary,
        "key_developments": [
            {"title": item.title, "detail": item.detail} for item in topic.key_developments
        ],
        "x_discussion": {
            "sentiment": topic.x_discussion.sentiment,
            "summary": topic.x_discussion.summary,
            "notable_posts": [
                {"author": post.author, "text": post.text, "url": post.url}
                for post in topic.x_discussion.notable_posts
            ],
        },
        "market_signals": [
            {"signal": item.signal, "detail": item.detail} for item in topic.market_signals
        ],
        "sources": [
            {"url": source.url, "title": source.title, "kind": source.kind}
            for source in topic.sources
        ],
    }
