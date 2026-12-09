# grok-pulse

A lightweight CLI that turns Grok's live X and web search into a daily technology and market briefing.

[![CI](https://github.com/DaramCho/Notebook/actions/workflows/grok-pulse.yml/badge.svg)](https://github.com/DaramCho/Notebook/actions/workflows/grok-pulse.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

This directory is the `grok-pulse` project inside [DaramCho/Notebook](https://github.com/DaramCho/Notebook). The GitHub Pages site at the repository root is separate.

## Features

- Topics from repeatable `--topic` flags or a TOML/YAML config file, with optional X handles and keywords.
- Live research through the xAI Responses API (`https://api.x.ai/v1/responses`) using the `web_search` and `x_search` tools. Model defaults to `grok-4.7` and can be changed with `--model`, `GROK_PULSE_MODEL`, or `XAI_MODEL`.
- One briefing per day, with a headline, key developments, X discussion and sentiment, market signals, and sources. Written to `briefings/YYYY-MM-DD.md` and `.json`.
- A short [Rich](https://github.com/Textualize/rich) summary in the terminal.
- `--dry-run` and `--mock`, plus automatic demo mode when `XAI_API_KEY` is unset. All three use bundled fixtures and make no network calls.
- Timeouts, retries with backoff on 408/429/5xx and connection errors, and explicit errors for a missing key, HTTP failures, and unparseable model output.

## Quick start

Install from this repository. The package lives in the `grok-pulse` subdirectory.

```bash
python -m pip install "grok-pulse @ git+https://github.com/DaramCho/Notebook.git#subdirectory=grok-pulse"
```

Or run it once with uv, without a virtualenv:

```bash
uvx --from "git+https://github.com/DaramCho/Notebook.git#subdirectory=grok-pulse" grok-pulse --dry-run --topic "AI agents" --topic "HBM memory"
```

A live briefing needs an API key from [console.x.ai](https://console.x.ai/):

```bash
export XAI_API_KEY="your-key"
grok-pulse --topic "AI agents" --topic "HBM memory" --lookback-days 2 --x-handle OpenAI
```

Copy [`.env.example`](.env.example) if you keep the key in a local env file. The CLI reads `XAI_API_KEY` from the environment. It does not take the key as a flag.

Without a key, the same command still writes a briefing. It prints a demo-mode notice and uses the bundled fixtures instead of calling xAI.

## Dry run

Captured from a fresh `pip` install of the wheel, with no API key and no network calls:

```bash
grok-pulse --dry-run --topic "AI agents" --topic "HBM memory" --date 2026-12-08 --output-dir briefings
```

```text
Dry run: writing a briefing from bundled fixtures (no network calls).
╭──────────────────────────────────────────────────────────────────────────────────────╮
│ Grok Pulse  2026-12-08   dry-run   grok-4.7   lookback 1d                            │
╰──────────────────────────────────────────────────────────────────────────────────────╯
Generated from bundled fixtures without calling the xAI API or the network. This is demo
data, not a live briefing.
╭───────────────────────────────────── AI agents ──────────────────────────────────────╮
│ Agent products are growing up: traces, budgets, and narrower tool loops              │
│ Over the last day, the practical story in AI agents moved away from open-ended       │
│ autonomy and toward systems that record every tool call, grade the trace, and stop   │
│ when a task budget is spent. Framework chatter clustered around MCP servers for      │
│ internal data, while operators asked for clearer failure modes when a browser or     │
│ ticket tool hangs.                                                                   │
│                                                                                      │
│ X sentiment: mixed                                                                   │
│ • Hosted trace grading shows up in agent runtimes                                    │
│ • MCP servers spread into design and warehouse workflows                             │
│ • Teams pilot per-task agent budgets                                                 │
│ • Market: Budget language is replacing seat-count language                           │
│ • Market: Narrow vertical agents are the ones with price tags                        │
│                                                                                      │
│ 5 source(s)                                                                          │
╰──────────────────────────────────────────────────────────────────────────────────────╯
╭───────────────────────────────────── HBM memory ─────────────────────────────────────╮
│ HBM stays on the critical path for accelerator deliveries                            │
│ Memory makers are still allocating HBM3E to a short list of accelerator customers,   │
│ and packaging, not wafer starts, is the constraint people keep citing.               │
│ Secondary-market chatter points to firm prices into early 2027, while buyers of      │
│ older HBM generations are being quoted longer lead times as capacity is steered to   │
│ the newest stack.                                                                    │
│                                                                                      │
│ X sentiment: mixed                                                                   │
│ • Advanced packaging remains the bottleneck                                          │
│ • HBM3E volume is concentrated in a few qualifications                               │
│ • Older HBM is not getting cheaper on cue                                            │
│ • Market: Prices for HBM3E are described as firm, not promotional                    │
│ • Market: Capex talk is about packaging tools, not only DRAM nodes                   │
│                                                                                      │
│ 5 source(s)                                                                          │
╰──────────────────────────────────────────────────────────────────────────────────────╯
Wrote briefings/2026-12-08.md
Wrote briefings/2026-12-08.json
```

The same dry-run summary, exported with Rich's `export_svg`:

![grok-pulse dry-run summary](docs/dry-run.svg)

`AI agents` and `HBM memory` have hand-written fixtures. Any other topic uses a generic fixture with the topic name filled in, still with no network calls. Fixture posts and URLs illustrate the output shape. They are not a live fetch. The briefing says so in a notice, and the JSON `mode` is `dry-run`, `mock`, or `demo`.

## Sample output

The command above writes `briefings/2026-12-08.md` and `briefings/2026-12-08.json`. Schema: [`schema/briefing.schema.json`](schema/briefing.schema.json) (`schema_version` `"1"`).

<details>
<summary>briefings/2026-12-08.md</summary>

```markdown
# Grok Pulse — 2026-12-08

- Model: `grok-4.7`
- Mode: `dry-run`
- Lookback: 1 day(s)
- Generated: 2026-12-08T22:55:30Z

> Generated from bundled fixtures without calling the xAI API or the network. This is demo data, not a live briefing.

## AI agents

**Agent products are growing up: traces, budgets, and narrower tool loops**

Over the last day, the practical story in AI agents moved away from open-ended autonomy and toward systems that record every tool call, grade the trace, and stop when a task budget is spent. Framework chatter clustered around MCP servers for internal data, while operators asked for clearer failure modes when a browser or ticket tool hangs.

### Key developments

- **Hosted trace grading shows up in agent runtimes.** Developer write-ups describe agent SDKs that store a step-by-step trace of tool calls and let teams grade those traces against a task rubric, instead of judging only the final message.
- **MCP servers spread into design and warehouse workflows.** New server announcements focus on narrow jobs: reading a warehouse table, filing a ticket, or pulling a design token. The pattern is a small, permissioned tool list rather than a general computer-use loop.
- **Teams pilot per-task agent budgets.** Operators are capping tool calls and wall-clock time per task after incidents where an agent retried a failing browser action until the queue piled up.

### X discussion

Sentiment: **mixed**

Posts praise visible traces and complain that demos still hide the cost of a long tool loop. The tone is curious, not euphoric: people want a replay button more than a fully autonomous employee.

- @OpenAI: Thread walking through a multi-step tool trace, including a failed browser step shown next to the grader's score. ([post](https://x.com/OpenAI/status/1861000000000000001))
- @github: Developers comparing MCP servers for issue trackers say the useful ones expose three or four calls and refuse everything else. ([post](https://x.com/github/status/1861000000000000003))

### Market signals

- **Budget language is replacing seat-count language.** Buyer notes talk about a monthly cap on agent tool calls for support teams, which reads more like usage-based infrastructure than a per-seat copilot.
- **Narrow vertical agents are the ones with price tags.** Announcements that name a system of record are the ones attaching a paid pilot. General do-anything agents are still framed as previews.

### Sources

1. [Agent runtime traces](https://openai.com/index/agent-runtime-traces) (web)
2. [x.com](https://x.com/OpenAI/status/1861000000000000001) (x)
3. [theinformation.com](https://www.theinformation.com/articles/enterprise-agent-budgets) (web)
4. [MCP specification](https://modelcontextprotocol.io/specification/2025-11-25) (web)
5. [x.com](https://x.com/github/status/1861000000000000003) (x)

## HBM memory

**HBM stays on the critical path for accelerator deliveries**

Memory makers are still allocating HBM3E to a short list of accelerator customers, and packaging, not wafer starts, is the constraint people keep citing. Secondary-market chatter points to firm prices into early 2027, while buyers of older HBM generations are being quoted longer lead times as capacity is steered to the newest stack.

### Key developments

- **Advanced packaging remains the bottleneck.** Notes from the supply chain keep pointing at CoWoS-class packaging slots and HBM stack assembly, rather than a shortage of DRAM wafers, as the reason accelerator shipments slip.
- **HBM3E volume is concentrated in a few qualifications.** Suppliers are described as running qualified 8-high and 12-high HBM3E for named accelerator programs first, with everyone else waiting on the next capacity tranche.
- **Older HBM is not getting cheaper on cue.** Buyers looking at HBM2E and early HBM3 for inference cards report that those parts are not clearing at a discount, because the same lines are being upgraded toward HBM3E.

### X discussion

Sentiment: **mixed**

Traders and hardware engineers agree supply is tight. They disagree on whether 2027 capacity announcements are real relief or a slide-deck date. Skepticism shows up whenever a post quotes a fully ramped quarter without a packaging number.

- @nvidia: Data-center thread reminding followers that accelerator lead times still follow HBM and packaging allocation, not GPU die alone. ([post](https://x.com/nvidia/status/1862000000000000001))
- @MicronTech: Replies to a capacity update ask how much of the new HBM output is already spoken for by existing qualifications. ([post](https://x.com/MicronTech/status/1862000000000000002))

### Market signals

- **Prices for HBM3E are described as firm, not promotional.** Desk commentary in the fixture window has sellers holding quotes and buyers pulling some demand forward rather than waiting on a price cut.
- **Capex talk is about packaging tools, not only DRAM nodes.** Market notes tie memory-maker capex commentary to bonders, stacking, and test capacity, the equipment that determines whether wafer output becomes shippable HBM.

### Sources

1. [reuters.com](https://www.reuters.com/technology/memory-makers-hbm-packaging-2026-12-07) (web)
2. [x.com](https://x.com/nvidia/status/1862000000000000001) (x)
3. [trendforce.com](https://www.trendforce.com/news/2026/12/07/hbm3e-allocation) (web)
4. [HBM packaging notes](https://www.semianalysis.com/p/hbm-packaging-bottleneck) (web)
5. [x.com](https://x.com/MicronTech/status/1862000000000000002) (x)
```

</details>

<details>
<summary>briefings/2026-12-08.json</summary>

```json
{
  "schema_version": "1",
  "generated_at": "2026-12-08T22:55:30Z",
  "as_of": "2026-12-08",
  "model": "grok-4.7",
  "mode": "dry-run",
  "lookback_days": 1,
  "notice": "Generated from bundled fixtures without calling the xAI API or the network. This is demo data, not a live briefing.",
  "topics": [
    {
      "topic": "AI agents",
      "headline": "Agent products are growing up: traces, budgets, and narrower tool loops",
      "summary": "Over the last day, the practical story in AI agents moved away from open-ended autonomy and toward systems that record every tool call, grade the trace, and stop when a task budget is spent. Framework chatter clustered around MCP servers for internal data, while operators asked for clearer failure modes when a browser or ticket tool hangs.",
      "key_developments": [
        {
          "title": "Hosted trace grading shows up in agent runtimes",
          "detail": "Developer write-ups describe agent SDKs that store a step-by-step trace of tool calls and let teams grade those traces against a task rubric, instead of judging only the final message."
        },
        {
          "title": "MCP servers spread into design and warehouse workflows",
          "detail": "New server announcements focus on narrow jobs: reading a warehouse table, filing a ticket, or pulling a design token. The pattern is a small, permissioned tool list rather than a general computer-use loop."
        },
        {
          "title": "Teams pilot per-task agent budgets",
          "detail": "Operators are capping tool calls and wall-clock time per task after incidents where an agent retried a failing browser action until the queue piled up."
        }
      ],
      "x_discussion": {
        "sentiment": "mixed",
        "summary": "Posts praise visible traces and complain that demos still hide the cost of a long tool loop. The tone is curious, not euphoric: people want a replay button more than a fully autonomous employee.",
        "notable_posts": [
          {
            "author": "@OpenAI",
            "text": "Thread walking through a multi-step tool trace, including a failed browser step shown next to the grader's score.",
            "url": "https://x.com/OpenAI/status/1861000000000000001"
          },
          {
            "author": "@github",
            "text": "Developers comparing MCP servers for issue trackers say the useful ones expose three or four calls and refuse everything else.",
            "url": "https://x.com/github/status/1861000000000000003"
          }
        ]
      },
      "market_signals": [
        {
          "signal": "Budget language is replacing seat-count language",
          "detail": "Buyer notes talk about a monthly cap on agent tool calls for support teams, which reads more like usage-based infrastructure than a per-seat copilot."
        },
        {
          "signal": "Narrow vertical agents are the ones with price tags",
          "detail": "Announcements that name a system of record are the ones attaching a paid pilot. General do-anything agents are still framed as previews."
        }
      ],
      "sources": [
        {
          "url": "https://openai.com/index/agent-runtime-traces",
          "title": "Agent runtime traces",
          "kind": "web"
        },
        {
          "url": "https://x.com/OpenAI/status/1861000000000000001",
          "title": "x.com",
          "kind": "x"
        },
        {
          "url": "https://www.theinformation.com/articles/enterprise-agent-budgets",
          "title": "theinformation.com",
          "kind": "web"
        },
        {
          "url": "https://modelcontextprotocol.io/specification/2025-11-25",
          "title": "MCP specification",
          "kind": "web"
        },
        {
          "url": "https://x.com/github/status/1861000000000000003",
          "title": "x.com",
          "kind": "x"
        }
      ]
    },
    {
      "topic": "HBM memory",
      "headline": "HBM stays on the critical path for accelerator deliveries",
      "summary": "Memory makers are still allocating HBM3E to a short list of accelerator customers, and packaging, not wafer starts, is the constraint people keep citing. Secondary-market chatter points to firm prices into early 2027, while buyers of older HBM generations are being quoted longer lead times as capacity is steered to the newest stack.",
      "key_developments": [
        {
          "title": "Advanced packaging remains the bottleneck",
          "detail": "Notes from the supply chain keep pointing at CoWoS-class packaging slots and HBM stack assembly, rather than a shortage of DRAM wafers, as the reason accelerator shipments slip."
        },
        {
          "title": "HBM3E volume is concentrated in a few qualifications",
          "detail": "Suppliers are described as running qualified 8-high and 12-high HBM3E for named accelerator programs first, with everyone else waiting on the next capacity tranche."
        },
        {
          "title": "Older HBM is not getting cheaper on cue",
          "detail": "Buyers looking at HBM2E and early HBM3 for inference cards report that those parts are not clearing at a discount, because the same lines are being upgraded toward HBM3E."
        }
      ],
      "x_discussion": {
        "sentiment": "mixed",
        "summary": "Traders and hardware engineers agree supply is tight. They disagree on whether 2027 capacity announcements are real relief or a slide-deck date. Skepticism shows up whenever a post quotes a fully ramped quarter without a packaging number.",
        "notable_posts": [
          {
            "author": "@nvidia",
            "text": "Data-center thread reminding followers that accelerator lead times still follow HBM and packaging allocation, not GPU die alone.",
            "url": "https://x.com/nvidia/status/1862000000000000001"
          },
          {
            "author": "@MicronTech",
            "text": "Replies to a capacity update ask how much of the new HBM output is already spoken for by existing qualifications.",
            "url": "https://x.com/MicronTech/status/1862000000000000002"
          }
        ]
      },
      "market_signals": [
        {
          "signal": "Prices for HBM3E are described as firm, not promotional",
          "detail": "Desk commentary in the fixture window has sellers holding quotes and buyers pulling some demand forward rather than waiting on a price cut."
        },
        {
          "signal": "Capex talk is about packaging tools, not only DRAM nodes",
          "detail": "Market notes tie memory-maker capex commentary to bonders, stacking, and test capacity, the equipment that determines whether wafer output becomes shippable HBM."
        }
      ],
      "sources": [
        {
          "url": "https://www.reuters.com/technology/memory-makers-hbm-packaging-2026-12-07",
          "title": "reuters.com",
          "kind": "web"
        },
        {
          "url": "https://x.com/nvidia/status/1862000000000000001",
          "title": "x.com",
          "kind": "x"
        },
        {
          "url": "https://www.trendforce.com/news/2026/12/07/hbm3e-allocation",
          "title": "trendforce.com",
          "kind": "web"
        },
        {
          "url": "https://www.semianalysis.com/p/hbm-packaging-bottleneck",
          "title": "HBM packaging notes",
          "kind": "web"
        },
        {
          "url": "https://x.com/MicronTech/status/1862000000000000002",
          "title": "x.com",
          "kind": "x"
        }
      ]
    }
  ]
}
```

</details>

Top-level JSON fields:

| Field | Meaning |
| --- | --- |
| `schema_version` | `"1"` |
| `generated_at` | UTC time the file was written (`YYYY-MM-DDTHH:MM:SSZ`) |
| `as_of` | Briefing date. The lookback window ends on this date |
| `model` | Model id sent to the API |
| `mode` | `live`, `dry-run`, `mock`, or `demo` |
| `lookback_days` | Calendar days in the window, including `as_of` |
| `notice` | Set for offline modes, `null` for a live run |
| `topics` | One object per topic: `headline`, `summary`, `key_developments`, `x_discussion`, `market_signals`, `sources` |

Each source is `{url, title, kind}`. `kind` is `x` for `x.com` and `twitter.com` URLs, and `web` otherwise. URLs are merged from the response `citations` list, `url_citation` annotations, and URLs in the model JSON. Duplicates are dropped.

A second run on the same date overwrites those two files.

## Why Grok?

Grok 4.7's knowledge cutoff is May 2026 ([models](https://docs.x.ai/developers/models)). It does not know what happened after that unless a search tool is enabled. That is the reason to call Grok for this job: the same request can read the web and X, then answer with citations.

Checked against docs.x.ai on 8 December 2026:

- The old Live Search `search_parameters` field on `POST /v1/chat/completions` has been removed. Requests that still send it fail.
- Real-time context is the Responses API, `POST https://api.x.ai/v1/responses`, with server-side tools.
- [`web_search`](https://docs.x.ai/developers/tools/web-search) browses the web.
- [`x_search`](https://docs.x.ai/developers/tools/x-search) searches posts on X. `allowed_x_handles` takes up to 20 handles, without `@`. `from_date` is inclusive and `to_date` is exclusive, both `YYYY-MM-DD`.
- Citations come back as a `citations` URL list and as inline `url_citation` annotations ([citations](https://docs.x.ai/developers/tools/citations)).
- The models guide says to use Grok 4.7 for chat and general work. That is the default here.

`web_search` has no date filter, so the prompt tells the model to prefer sources inside the window. The date range is applied on `x_search`. A one-day lookback is the `as_of` date only. `--lookback-days 7` on 2026-12-08 searches posts from 2026-12-02 through 2026-12-08, which is `from_date=2026-12-02` and `to_date=2026-12-09`.

A live request looks like this:

```json
{
  "model": "grok-4.7",
  "input": [
    {"role": "system", "content": "You are Grok Pulse..."},
    {"role": "user", "content": "Topic: AI agents\n..."}
  ],
  "tools": [
    {"type": "web_search"},
    {
      "type": "x_search",
      "from_date": "2026-12-08",
      "to_date": "2026-12-09",
      "allowed_x_handles": ["OpenAI"]
    }
  ],
  "max_output_tokens": 4096
}
```

`allowed_x_handles` is omitted when you do not pass handles. The tool is never sent together with `excluded_x_handles`. X Search is billed per post and profile fetched, on top of token prices. See the X Search docs for current rates.

## Configuration

CLI flags override the config file. If you pass any `--topic`, those topics are used and the config file's topic list is ignored. Handles and keywords on the command line are still applied.

```bash
grok-pulse --config examples/pulse.toml --date 2026-12-08
grok-pulse --topic "AI agents" --topic "HBM memory" --keyword MCP --x-handle OpenAI --format md
```

[`examples/pulse.toml`](examples/pulse.toml):

```toml
# grok-pulse config. CLI flags override these values.
# Topics that omit x_handles or keywords inherit the top-level lists.

model = "grok-4.7"
lookback_days = 2
output_dir = "briefings"
format = "both" # md, json, or both
timeout_seconds = 90

x_handles = ["OpenAI"]
keywords = ["agents"]

[[topics]]
name = "AI agents"
x_handles = ["OpenAI", "github"]
keywords = ["agent framework", "MCP"]

[[topics]]
name = "HBM memory"
# x_handles omitted, so the top-level handle list is used.
keywords = ["HBM3E", "SK hynix"]
```

[`examples/pulse.yaml`](examples/pulse.yaml) is the same settings in YAML. A topic table may use `name` or `topic`. A topic that omits `x_handles` or `keywords` inherits the top-level lists. String topics (`topics = ["AI agents"]`) inherit both.

| Key | Meaning | Default |
| --- | --- | --- |
| `model` | Model id | `grok-4.7` |
| `lookback_days` | Days ending on the briefing date, including that date (1–90) | `1` |
| `output_dir` | Where `YYYY-MM-DD.md` / `.json` are written | `briefings` |
| `format` | `md`, `json`, or `both` (`markdown` is accepted as `md`) | `both` |
| `timeout_seconds` | HTTP timeout, 1–600 | `90` |
| `x_handles` | Default handles, without `@`, max 20 | none |
| `keywords` | Default search hints, max 20 | none |
| `topics` | List of names, or list of tables | required unless you pass `--topic` |

Model resolution order: `--model`, then `GROK_PULSE_MODEL`, then `XAI_MODEL`, then `model` in the config file, then `grok-4.7`.

| Flag | Meaning |
| --- | --- |
| `--topic` | Repeat to add a topic |
| `--config` | `.toml`, `.yaml`, or `.yml` |
| `--x-handle`, `--keyword` | Repeatable. `@` on a handle is stripped |
| `--lookback-days`, `--date`, `--output-dir`, `--format`, `--model`, `--timeout` | Override the config |
| `--dry-run`, `--mock` | Fixtures only. `--mock` is an alias with a different `mode` label |
| `--require-key` | Exit 2 when `XAI_API_KEY` is missing instead of demo mode |
| `--version`, `-h`, `--help` | Version and help |

## Errors

| Situation | What happens |
| --- | --- |
| No key, no `--dry-run` / `--mock` | Demo mode, exit 0, with a notice |
| `--require-key` and no key | Exit 2 |
| No topics | Exit 2 |
| Bad config, handle, date, or format | Exit 2 |
| HTTP 401/400 and other non-retryable statuses | Exit 1, no retry. The API `error.message` is printed. The key is not |
| 408, 429, 500, 502, 503, 504, timeout, or connection error | Up to 3 attempts. Backoff is 0.5s, then 1s, capped at 8s. A numeric `Retry-After` is honored up to 30s |
| Model output is not the expected JSON object | Exit 1 |

## Development

```bash
cd grok-pulse
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
ruff check src tests
ruff format --check src tests
pytest
grok-pulse --dry-run --topic "AI agents"
```

Tests use `respx` and never open a socket. CI runs that same ruff and pytest check on Python 3.10, 3.11, and 3.12.

## Roadmap

- Stream tool-call progress while Grok searches, instead of waiting for the full response.
- A `--max-turns` cap so a live run cannot keep searching.
- Diff today's JSON against the previous briefing in the output directory.
- Optional delivery of the Markdown file to Slack or email.

## License

MIT. Copyright 2026 DaramCho. See [LICENSE](LICENSE).
