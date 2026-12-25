# Too Early Engine MCP server

Stdio MCP server that exposes the Too Early Engine API to Claude Code and any
MCP client. It is a thin proxy: every answer comes from the API at
`TOO_EARLY_API_URL`. If the API is down or returns an error, the tool returns
an MCP error result (`is_error: true`) naming the cause. It never makes up an
answer.

Built on the official `mcp` Python SDK (2.x, `MCPServer`).

## Tools

| Tool | API call | Returns |
| --- | --- | --- |
| `analyze_idea(idea, budget_usd=0.5)` | `POST /v1/analyze` (verdict) | Full `AnalysisResult`, same shape as the API |
| `founder_brief(idea?, skills?, interests?, budget?, time?, location?, budget_usd=0.5)` (no idea: pass skills or interests) | `POST /v1/analyze` (founder) | `run_id`, `demo`, `verdict`, `brief_markdown` (one-page brief) |
| `check_wake_conditions(idea? \| run_id?)` | `GET /v1/runs/{id}` or `POST /v1/analyze` | `wake_conditions[]` plus verdict and demo flag |
| `trend_metrics(metric?)` | `GET /v1/metrics/trends` | `metrics[]`, optionally filtered by name |

Errors use the contract codes: `provider_down`, `budget_exceeded`,
`rate_limited`, `invalid_input`.

## Install (one command)

Start the API first (see `services/api`; demo mode needs no keys), then:

```bash
./plugins/mcp-server/install.sh
```

This creates `plugins/mcp-server/.venv`, installs the server, and, if the
`claude` CLI is on your PATH, registers it with Claude Code at user scope.
Otherwise it prints a JSON block for your MCP client. Set
`TOO_EARLY_API_URL` before running to point at a non-local API.

### Claude Code by hand

```bash
claude mcp add too-early-engine -e TOO_EARLY_API_URL=http://localhost:8000 \
  -- uvx --from /absolute/path/to/plugins/mcp-server too-early-mcp
```

Or install the whole plugin (MCP server + skill) from `plugins/`, which holds
`.claude-plugin/plugin.json`. The plugin launches the server with `uvx`, so
[uv](https://docs.astral.sh/uv/) must be installed.

### Generic MCP clients (Claude Desktop, Cursor, others)

```json
{
  "mcpServers": {
    "too-early-engine": {
      "command": "/absolute/path/to/plugins/mcp-server/.venv/bin/too-early-mcp",
      "env": { "TOO_EARLY_API_URL": "http://localhost:8000" }
    }
  }
}
```

## Configuration

See `.env.example`. `TOO_EARLY_API_URL` (default `http://localhost:8000`,
http/https only), `TOO_EARLY_API_KEY` (optional, sent as
`Authorization: Bearer`), `TOO_EARLY_TIMEOUT_S` (default 120).

## Tests

```bash
cd plugins && python -m venv .venv && .venv/bin/pip install -e "mcp-server[test]"
.venv/bin/python -m pytest -q
```

The tests run a fake API on a local port, cover every tool, every error path
(API down, HTTP errors, non-JSON, wrong shape, bad input), and do one real
stdio handshake against a spawned server process.
