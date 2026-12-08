"""Markdown, JSON, and terminal renderers."""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from grok_pulse.models import Briefing, TopicBriefing, briefing_to_dict


def render_markdown(briefing: Briefing) -> str:
    lines = [
        f"# Grok Pulse — {briefing.as_of.isoformat()}",
        "",
        f"- Model: `{briefing.model}`",
        f"- Mode: `{briefing.mode}`",
        f"- Lookback: {briefing.lookback_days} day(s)",
        f"- Generated: {briefing_to_dict(briefing)['generated_at']}",
        "",
    ]
    if briefing.notice:
        lines.extend([f"> {briefing.notice}", ""])
    for topic in briefing.topics:
        lines.extend(_topic_markdown(topic))
    return "\n".join(lines).rstrip() + "\n"


def render_json(briefing: Briefing) -> str:
    return json.dumps(briefing_to_dict(briefing), indent=2, ensure_ascii=False) + "\n"


def render_terminal(briefing: Briefing, console: Console | None = None) -> None:
    """Print a short rich summary. The full briefing is the file on disk."""
    console = console or Console(highlight=False)
    header = Text()
    header.append("Grok Pulse  ", style="bold")
    header.append(briefing.as_of.isoformat(), style="cyan")
    header.append(f"   {briefing.mode}   {briefing.model}   lookback {briefing.lookback_days}d")
    console.print(Panel(header, border_style="cyan"))
    if briefing.notice:
        console.print(f"[yellow]{briefing.notice}[/yellow]")
    for topic in briefing.topics:
        body = Text()
        body.append(topic.headline + "\n", style="bold")
        body.append(topic.summary + "\n\n")
        body.append(f"X sentiment: {topic.x_discussion.sentiment}\n", style="magenta")
        for item in topic.key_developments[:3]:
            body.append(f"• {item.title}\n")
        for signal in topic.market_signals[:2]:
            body.append(f"• Market: {signal.signal}\n", style="green")
        body.append(f"\n{len(topic.sources)} source(s)")
        console.print(Panel(body, title=topic.topic, border_style="blue"))


def write_outputs(briefing: Briefing, output_dir: Path, formats: tuple[str, ...]) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = briefing.as_of.isoformat()
    written: list[Path] = []
    if "md" in formats:
        path = output_dir / f"{stem}.md"
        path.write_text(render_markdown(briefing), encoding="utf-8")
        written.append(path)
    if "json" in formats:
        path = output_dir / f"{stem}.json"
        path.write_text(render_json(briefing), encoding="utf-8")
        written.append(path)
    return written


def _topic_markdown(topic: TopicBriefing) -> list[str]:
    lines = [
        f"## {topic.topic}",
        "",
        f"**{topic.headline}**",
        "",
        topic.summary,
        "",
        "### Key developments",
        "",
    ]
    if topic.key_developments:
        for item in topic.key_developments:
            detail = f" {item.detail}" if item.detail else ""
            lines.append(f"- **{item.title}.**{detail}")
    else:
        lines.append("- None reported.")
    lines.extend(["", "### X discussion", ""])
    lines.append(f"Sentiment: **{topic.x_discussion.sentiment}**")
    lines.append("")
    if topic.x_discussion.summary:
        lines.append(topic.x_discussion.summary)
        lines.append("")
    if topic.x_discussion.notable_posts:
        for post in topic.x_discussion.notable_posts:
            author = post.author or "Unknown"
            link = f" ([post]({post.url}))" if post.url else ""
            lines.append(f"- {author}: {post.text}{link}")
    else:
        lines.append("- No notable posts captured.")
    lines.extend(["", "### Market signals", ""])
    if topic.market_signals:
        for item in topic.market_signals:
            detail = f" {item.detail}" if item.detail else ""
            lines.append(f"- **{item.signal}.**{detail}")
    else:
        lines.append("- None reported.")
    lines.extend(["", "### Sources", ""])
    if topic.sources:
        for index, source in enumerate(topic.sources, start=1):
            lines.append(f"{index}. [{source.title}]({source.url}) ({source.kind})")
    else:
        lines.append("No sources returned.")
    lines.append("")
    return lines
