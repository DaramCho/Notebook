"""Request bodies for the xAI Responses API."""

from __future__ import annotations

from datetime import date, timedelta

from grok_pulse.config import TopicSpec

# xAI applies from_date at 00:00 UTC and treats to_date as exclusive
# (the following midnight). Docs: https://docs.x.ai/developers/tools/x-search
SYSTEM_PROMPT = (
    "You are Grok Pulse, a research analyst who writes a daily technology and market "
    "briefing. Use the web_search and x_search tools before you answer. Ground every "
    "claim in those results. Prefer primary sources and, when handles are listed, posts "
    "from those accounts. Do not invent URLs, prices, or quotations. "
    "Reply with one JSON object and no surrounding markdown."
)


def search_window(as_of: date, lookback_days: int) -> tuple[date, date]:
    """Inclusive start date and exclusive ``to_date`` for ``x_search``.

    ``lookback_days`` is the number of calendar days in the window, ending on
    ``as_of`` and including that date. A one-day window is only ``as_of``.
    """
    start = as_of - timedelta(days=lookback_days - 1)
    end = as_of + timedelta(days=1)
    return start, end


def build_tools(topic: TopicSpec, *, as_of: date, lookback_days: int) -> list[dict[str, object]]:
    """Build ``web_search`` and ``x_search`` tools.

    ``web_search`` has no date filter in the current API, so the date window is
    applied to ``x_search`` and restated in the prompt for the web results.
    ``allowed_x_handles`` is omitted when the topic has no handles. It cannot be
    combined with ``excluded_x_handles``.
    """
    start, end = search_window(as_of, lookback_days)
    x_tool: dict[str, object] = {
        "type": "x_search",
        "from_date": start.isoformat(),
        "to_date": end.isoformat(),
    }
    if topic.x_handles:
        x_tool["allowed_x_handles"] = list(topic.x_handles)
    return [{"type": "web_search"}, x_tool]


def user_prompt(topic: TopicSpec, *, as_of: date, lookback_days: int) -> str:
    start, _end = search_window(as_of, lookback_days)
    handles = ", ".join(f"@{handle}" for handle in topic.x_handles) or "(none)"
    keywords = ", ".join(topic.keywords) or "(none)"
    return (
        f"Topic: {topic.name}\n"
        f"As of: {as_of.isoformat()}\n"
        f"Lookback window: {lookback_days} calendar day(s), from {start.isoformat()} "
        f"through {as_of.isoformat()} inclusive.\n"
        "For web results, prefer sources published inside that window.\n"
        f"X handles to weigh: {handles}\n"
        f"Keywords to include in searches: {keywords}\n"
        "\n"
        "Return a JSON object with these keys:\n"
        "- headline: one sentence\n"
        "- summary: a short paragraph of 2-4 sentences\n"
        "- key_developments: array of objects with title and detail\n"
        "- x_discussion: object with sentiment (positive, negative, mixed, or neutral), "
        "summary, and notable_posts (array of objects with author, text, and url)\n"
        "- market_signals: array of objects with signal and detail\n"
        "\n"
        "Keep notable_posts to at most 5 items, and only include posts the search returned. "
        "Sentiment should describe the posts, not a price target.\n"
    )


def build_payload(
    topic: TopicSpec,
    *,
    model: str,
    as_of: date,
    lookback_days: int,
) -> dict[str, object]:
    """JSON body for ``POST /v1/responses``."""
    return {
        "model": model,
        "input": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": user_prompt(topic, as_of=as_of, lookback_days=lookback_days),
            },
        ],
        "tools": build_tools(topic, as_of=as_of, lookback_days=lookback_days),
        "max_output_tokens": 4096,
    }
