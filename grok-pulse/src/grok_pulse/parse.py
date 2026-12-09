"""Turn a Responses API payload into one topic briefing."""

from __future__ import annotations

import json
import re
from urllib.parse import urlparse

from grok_pulse.errors import ParseError
from grok_pulse.models import (
    Development,
    Discussion,
    MarketSignal,
    Post,
    Source,
    TopicBriefing,
)

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)
_X_HOSTS = {"x.com", "twitter.com", "mobile.twitter.com"}


def parse_response(payload: object, *, topic: str) -> TopicBriefing:
    """Parse model JSON plus citation metadata into a :class:`TopicBriefing`."""
    if not isinstance(payload, dict):
        raise ParseError("API response was not a JSON object.")
    data = _extract_json_object(_extract_output_text(payload))
    sources = _collect_sources(payload, data)
    return TopicBriefing(
        topic=topic,
        headline=_required_text(data, "headline"),
        summary=_required_text(data, "summary"),
        key_developments=_developments(data.get("key_developments")),
        x_discussion=_discussion(data.get("x_discussion")),
        market_signals=_signals(data.get("market_signals")),
        sources=sources,
    )


def _extract_output_text(payload: dict[str, object]) -> str:
    chunks: list[str] = []
    output = payload.get("output")
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if isinstance(content, str):
                chunks.append(content)
            elif isinstance(content, list):
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    part_type = part.get("type", "output_text")
                    text = part.get("text")
                    if part_type == "output_text" and isinstance(text, str):
                        chunks.append(text)
    if not chunks and isinstance(payload.get("output_text"), str):
        chunks.append(payload["output_text"])
    if not chunks:
        choices = payload.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            message = choices[0].get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                chunks.append(message["content"])
    text = "\n".join(chunk.strip() for chunk in chunks if chunk.strip()).strip()
    if not text:
        raise ParseError("API response did not include any output text.")
    return text


def _extract_json_object(text: str) -> dict[str, object]:
    fenced = _FENCE.search(text)
    candidate = fenced.group(1).strip() if fenced else text.strip()
    value = _loads_object(candidate)
    if value is None:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start == -1 or end <= start:
            raise ParseError("Model output was not a JSON object.")
        value = _loads_object(candidate[start : end + 1])
    if not isinstance(value, dict):
        raise ParseError("Model output JSON must be an object.")
    return value


def _loads_object(text: str) -> object | None:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _collect_sources(payload: dict[str, object], model: dict[str, object]) -> tuple[Source, ...]:
    ordered: dict[str, str] = {}

    def add(url: object, title: object = "") -> None:
        if not isinstance(url, str) or not _is_http_url(url):
            return
        cleaned = _clean_title(title if isinstance(title, str) else "", url)
        host = _host(url)
        if url not in ordered:
            ordered[url] = cleaned
        elif ordered[url] == host and cleaned != host:
            ordered[url] = cleaned

    citations = payload.get("citations")
    if isinstance(citations, list):
        for item in citations:
            if isinstance(item, str):
                add(item)
            elif isinstance(item, dict):
                add(item.get("url"), item.get("title") or "")
    output = payload.get("output")
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, dict) or not isinstance(item.get("content"), list):
                continue
            for part in item["content"]:
                if not isinstance(part, dict):
                    continue
                annotations = part.get("annotations")
                if not isinstance(annotations, list):
                    continue
                for annotation in annotations:
                    if not isinstance(annotation, dict):
                        continue
                    if annotation.get("type") not in {None, "url_citation"}:
                        continue
                    add(annotation.get("url"), annotation.get("title") or "")
    for source in _model_source_urls(model):
        add(source, "")
    discussion = model.get("x_discussion")
    if isinstance(discussion, dict):
        posts = discussion.get("notable_posts")
        if isinstance(posts, list):
            for post in posts:
                if isinstance(post, dict):
                    add(post.get("url"), "")
    return tuple(
        Source(url=url, title=title, kind=source_kind(url)) for url, title in ordered.items()
    )


def _model_source_urls(model: dict[str, object]) -> list[object]:
    raw = model.get("sources")
    if not isinstance(raw, list):
        return []
    urls: list[object] = []
    for item in raw:
        if isinstance(item, str):
            urls.append(item)
        elif isinstance(item, dict):
            urls.append(item.get("url"))
    return urls


def source_kind(url: str) -> str:
    host = _host(url)
    if host in _X_HOSTS or host.endswith(".x.com"):
        return "x"
    return "web"


def _host(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _is_http_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _clean_title(title: str, url: str) -> str:
    cleaned = title.strip()
    if not cleaned or cleaned.isdigit():
        return _host(url) or url
    return cleaned


def _required_text(data: dict[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ParseError(f"Model output is missing a non-empty {key}.")
    return value.strip()


def _developments(value: object) -> tuple[Development, ...]:
    items = []
    for index, item in enumerate(_objects(value, field="key_developments")):
        title = _item_text(item, "title", field=f"key_developments[{index}]")
        detail = _item_text(item, "detail", field=f"key_developments[{index}]")
        if not title:
            raise ParseError(f"key_developments[{index}].title must not be empty.")
        items.append(Development(title=title, detail=detail))
    return tuple(items)


def _signals(value: object) -> tuple[MarketSignal, ...]:
    items = []
    for index, item in enumerate(_objects(value, field="market_signals")):
        signal = _item_text(item, "signal", field=f"market_signals[{index}]")
        detail = _item_text(item, "detail", field=f"market_signals[{index}]")
        if not signal:
            raise ParseError(f"market_signals[{index}].signal must not be empty.")
        items.append(MarketSignal(signal=signal, detail=detail))
    return tuple(items)


def _discussion(value: object) -> Discussion:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ParseError("x_discussion must be an object.")
    sentiment = value.get("sentiment", "unknown")
    if sentiment is None:
        sentiment = "unknown"
    if not isinstance(sentiment, str):
        raise ParseError("x_discussion.sentiment must be a string.")
    sentiment = sentiment.strip().lower() or "unknown"
    summary = value.get("summary", "")
    if summary is None:
        summary = ""
    if not isinstance(summary, str):
        raise ParseError("x_discussion.summary must be a string.")
    posts = []
    for index, item in enumerate(_objects(value.get("notable_posts"), field="notable_posts")):
        author = _author(_item_text(item, "author", field=f"notable_posts[{index}]"))
        text = _item_text(item, "text", field=f"notable_posts[{index}]")
        url = _item_text(item, "url", field=f"notable_posts[{index}]")
        if url and not _is_http_url(url):
            raise ParseError(f"notable_posts[{index}].url is not an HTTP URL.")
        posts.append(Post(author=author, text=text, url=url))
    return Discussion(sentiment=sentiment, summary=summary.strip(), notable_posts=tuple(posts))


def _author(value: str) -> str:
    if not value:
        return ""
    if value.startswith("@"):
        return value
    return f"@{value}"


def _objects(value: object, *, field: str) -> list[dict[str, object]]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ParseError(f"{field} must be an array.")
    items: list[dict[str, object]] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ParseError(f"{field}[{index}] must be an object.")
        items.append(item)
    return items


def _item_text(item: dict[str, object], key: str, *, field: str) -> str:
    if key not in item or item[key] is None:
        return ""
    value = item[key]
    if not isinstance(value, str):
        raise ParseError(f"{field}.{key} must be a string.")
    return value.strip()
