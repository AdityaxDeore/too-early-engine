#!/usr/bin/env bash
# One-command setup: build a local venv, install the server, register it with
# Claude Code when the `claude` CLI is present, else print generic MCP config.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$HERE/.venv"
API_URL="${TOO_EARLY_API_URL:-http://localhost:8000}"

python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet "$HERE"
BIN="$VENV/bin/too-early-mcp"
echo "Installed: $BIN"

if command -v claude >/dev/null 2>&1; then
  claude mcp add too-early-engine --scope user -e TOO_EARLY_API_URL="$API_URL" -- "$BIN"
  echo "Registered with Claude Code as 'too-early-engine' (API: $API_URL)."
else
  cat <<JSON
Claude Code CLI not found. Add this to your MCP client's config:
{
  "mcpServers": {
    "too-early-engine": {
      "command": "$BIN",
      "env": {"TOO_EARLY_API_URL": "$API_URL"}
    }
  }
}
JSON
fi
