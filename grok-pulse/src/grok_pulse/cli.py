"""Command-line interface for grok-pulse."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from grok_pulse import __version__
from grok_pulse.config import load_file_config, parse_as_of, resolve_run
from grok_pulse.errors import APIError, ConfigError, GrokPulseError, ParseError
from grok_pulse.render import render_terminal, write_outputs
from grok_pulse.run import generate

app = typer.Typer(
    add_completion=False,
    no_args_is_help=False,
    context_settings={"help_option_names": ["-h", "--help"]},
    help=("Generate a daily technology and market briefing with Grok's live X and web search."),
)

_DEMO_NOTICE = "No XAI_API_KEY set. Demo mode is using bundled fixtures (no network calls)."
_DRY_RUN_NOTICE = "Dry run: writing a briefing from bundled fixtures (no network calls)."
_MOCK_NOTICE = "Mock run: writing a briefing from bundled fixtures (no network calls)."


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"grok-pulse {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def command(
    topic: Annotated[
        list[str] | None,
        typer.Option("--topic", help="Topic to research. Repeat the flag for more than one."),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option("--config", help="TOML or YAML config file."),
    ] = None,
    x_handle: Annotated[
        list[str] | None,
        typer.Option("--x-handle", help="X handle to weigh, without @. Repeat to add more."),
    ] = None,
    keyword: Annotated[
        list[str] | None,
        typer.Option("--keyword", help="Search keyword. Repeat to add more."),
    ] = None,
    lookback_days: Annotated[
        int | None,
        typer.Option(
            "--lookback-days",
            min=1,
            help="Calendar days ending on --date, including that date. Default: 1.",
        ),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir", help="Directory for YYYY-MM-DD.md and .json. Default: briefings."
        ),
    ] = None,
    output_format: Annotated[
        str | None,
        typer.Option("--format", help="md, json, or both. Default: both."),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option(
            "--model",
            help="Model id. Overrides GROK_PULSE_MODEL, XAI_MODEL, and the config file.",
        ),
    ] = None,
    as_of: Annotated[
        str | None,
        typer.Option("--date", help="Briefing date, YYYY-MM-DD. Default: today."),
    ] = None,
    timeout: Annotated[
        float | None,
        typer.Option("--timeout", help="HTTP timeout in seconds. Default: 90."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Write a fixture briefing and do not call the network."),
    ] = False,
    mock: Annotated[
        bool,
        typer.Option("--mock", help="Alias of --dry-run."),
    ] = False,
    require_key: Annotated[
        bool,
        typer.Option(
            "--require-key",
            help="Exit with an error when XAI_API_KEY is missing instead of demo mode.",
        ),
    ] = False,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_print_version,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Write briefings/YYYY-MM-DD.md and .json for the requested topics.

    A live run calls the xAI Responses API (https://api.x.ai/v1/responses) with
    the web_search and x_search tools. The key is read from XAI_API_KEY.
    Without a key, the command runs in demo mode on bundled fixtures.
    """
    del version  # handled by the eager callback
    console = Console(highlight=False)
    error_console = Console(stderr=True, highlight=False)
    try:
        mode, preface = _mode(dry_run=dry_run, mock=mock, require_key=require_key)
        file_config = load_file_config(config) if config else None
        run_config = resolve_run(
            cli_topics=topic,
            cli_handles=x_handle,
            cli_keywords=keyword,
            config=file_config,
            lookback_days=lookback_days,
            output_dir=output_dir,
            output_format=output_format,
            model=model,
            as_of=parse_as_of(as_of) if as_of else date.today(),
            timeout=timeout,
            mode=mode,
            api_key=os.environ.get("XAI_API_KEY"),
        )
        if preface:
            console.print(f"[yellow]{preface}[/yellow]")
        briefing = generate(run_config)
        written = write_outputs(briefing, run_config.output_dir, run_config.formats)
        render_terminal(briefing, console)
        for path in written:
            console.print(f"Wrote {path}")
    except (ConfigError, typer.BadParameter) as exc:
        error_console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=2) from exc
    except (APIError, ParseError, GrokPulseError) as exc:
        error_console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc


def _mode(*, dry_run: bool, mock: bool, require_key: bool) -> tuple[str, str | None]:
    if dry_run:
        return "dry-run", _DRY_RUN_NOTICE
    if mock:
        return "mock", _MOCK_NOTICE
    api_key = os.environ.get("XAI_API_KEY", "").strip()
    if api_key:
        return "live", None
    if require_key:
        raise ConfigError("XAI_API_KEY is not set. Export it, or run with --dry-run or --mock.")
    return "demo", _DEMO_NOTICE


def main() -> None:
    """Console-script entry point."""
    app()
