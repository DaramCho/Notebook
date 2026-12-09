# grok-pulse

**A Python CLI that turns Grok's live X and web search into a daily technology and market briefing.**

[![CI](https://github.com/DaramCho/Notebook/actions/workflows/grok-pulse.yml/badge.svg)](https://github.com/DaramCho/Notebook/actions/workflows/grok-pulse.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](grok-pulse/LICENSE)

`grok-pulse` asks Grok to research a set of topics with real-time web and X access, then writes one
briefing per day — headline, key developments, X discussion and sentiment, market signals, and cited
sources — as Markdown and JSON.

```bash
uvx --from "git+https://github.com/DaramCho/Notebook.git#subdirectory=grok-pulse" grok-pulse --dry-run
```

The whole project lives in [`grok-pulse/`](grok-pulse/). Full documentation:
[`grok-pulse/README.md`](grok-pulse/README.md).

## How it works

Grok 4.7's knowledge cutoff is in the past, so a plain prompt cannot answer "what happened today."
`grok-pulse` calls the xAI Responses API (`https://api.x.ai/v1/responses`) with two server-side
tools enabled — [`web_search`](https://docs.x.ai/developers/tools/web-search) for the web and
[`x_search`](https://docs.x.ai/developers/tools/x-search) for posts on X — and asks for a structured
briefing that cites what it found. Search results come back as citations that the CLI merges into a
per-topic source list.

## Quick start

Run it once with [uv](https://docs.astral.sh/uv/), with no virtualenv:

```bash
uvx --from "git+https://github.com/DaramCho/Notebook.git#subdirectory=grok-pulse" \
  grok-pulse --dry-run --topic "AI agents" --topic "HBM memory"
```

Or install it with pip:

```bash
python -m pip install "grok-pulse @ git+https://github.com/DaramCho/Notebook.git#subdirectory=grok-pulse"
```

A live briefing needs an API key from [console.x.ai](https://console.x.ai/):

```bash
export XAI_API_KEY="your-key"
grok-pulse --topic "AI agents" --topic "HBM memory" --lookback-days 2 --x-handle OpenAI
```

Without a key the same command still produces a briefing: it prints a demo notice and writes the
files from bundled fixtures, with no network calls. The output lands in
`briefings/YYYY-MM-DD.md` and `briefings/YYYY-MM-DD.json`.

## Features

- **Live research through Grok.** xAI Responses API with the `web_search` and `x_search` tools; the
  model defaults to `grok-4.7` and can be changed with `--model`, `GROK_PULSE_MODEL`, or `XAI_MODEL`.
- **One briefing per day.** Per topic: a headline, a summary, key developments, X discussion with
  sentiment, market signals, and sources — written to Markdown and JSON against a versioned schema,
  plus a short [Rich](https://github.com/Textualize/rich) summary in the terminal.
- **Offline demo modes.** `--dry-run`, `--mock`, and automatic demo mode when `XAI_API_KEY` is unset
  all use bundled fixtures and make no network calls, so the project can be tried and reviewed
  without a key.
- **Configurable topics.** Repeatable `--topic` flags or a TOML/YAML config file, with optional X
  handles and keywords that can also be set per topic.
- **Built for real use.** Timeouts, retries with backoff on 408/429/5xx and connection errors, and
  explicit errors for a missing key, HTTP failures, and unparseable model output.
- **Tested.** 49 tests, all passing, with `ruff` lint/format checks, on Python 3.10, 3.11, and 3.12
  in CI. The tests use `respx` and never open a socket.

## Repository layout

| Path | What it is |
| --- | --- |
| [`grok-pulse/`](grok-pulse/) | The CLI project: `src/grok_pulse/`, `tests/`, `examples/` (TOML and YAML config), `schema/`, and its own [README](grok-pulse/README.md) |
| [`.github/workflows/grok-pulse.yml`](.github/workflows/grok-pulse.yml) | CI: ruff, pytest, and a dry-run smoke test of the console script on Python 3.10–3.12 |
| [`index.html`](index.html) | Small GitHub Pages landing page, unrelated to `grok-pulse` |

## Documentation

[`grok-pulse/README.md`](grok-pulse/README.md) covers everything: the full flag and config
reference, captured dry-run output, the JSON briefing schema, notes on the current xAI API, and the
development workflow (`pip install -e ".[dev]"`, `ruff`, `pytest`).

## License

MIT © 2026 DaramCho — see [`grok-pulse/LICENSE`](grok-pulse/LICENSE).

## GitHub Pages

The repository root also hosts a small GitHub Pages site published from `index.html`
(https://daramcho.github.io/Notebook/). It is kept from the original setup and is not part of
`grok-pulse`.
