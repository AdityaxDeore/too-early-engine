"""Too Early Engine MCP server (stdio).

Every tool proxies the HTTP API at ``TOO_EARLY_API_URL``. When the API fails,
the tool returns an MCP error result naming the cause; it never generates an
answer on its own.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from founder_brief import BriefError, render_brief
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from too_early_mcp.client import ApiClient, ApiError

MAX_IDEA_CHARS = 2000
MAX_LIST_ITEMS = 10
RUN_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")

INSTRUCTIONS = (
    "Too Early Engine: sourced history of earlier attempts at an idea, why they failed, "
    "and whether each blocker has cleared. Results carry source URLs; show them. If "
    "'demo' is true, say the answer came from offline seed data."
)

mcp = MCPServer("too-early-engine", instructions=INSTRUCTIONS, version="0.1.0")


def _idea(idea: str) -> str:
    cleaned = " ".join(idea.split())
    if not cleaned:
        raise ToolError("invalid_input: idea must not be empty")
    if len(cleaned) > MAX_IDEA_CHARS:
        raise ToolError(f"invalid_input: idea is longer than {MAX_IDEA_CHARS} characters")
    return cleaned


def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    try:
        client = ApiClient.from_env()
        return client.get(path) if method == "GET" else client.post(path, body or {})
    except ApiError as exc:
        raise ToolError(f"{exc.code}: {exc.message}") from exc


def _analysis(body: dict[str, Any]) -> dict[str, Any]:
    result = _call("POST", "/v1/analyze", body)
    if "idea" not in result or "verdict" not in result:
        raise ToolError("provider_down: API response is not an AnalysisResult")
    return result


@mcp.tool()
def analyze_idea(idea: str, budget_usd: float = 0.5) -> dict[str, Any]:
    """Check whether an idea was tried before, why it failed, and whether those blockers
    have cleared today. Returns the full AnalysisResult (verdict, sourced attempts,
    blockers with evidence, wake conditions, cost panel, trace)."""
    if budget_usd <= 0:
        raise ToolError("invalid_input: budget_usd must be positive")
    return _analysis({"idea": _idea(idea), "mode": "verdict", "budget_usd": budget_usd})


@mcp.tool()
def founder_brief(
    idea: str = "",
    skills: list[str] | None = None,
    interests: list[str] | None = None,
    budget: Literal["low", "medium", "high"] = "low",
    time: Literal["weeks", "months"] = "weeks",
    location: str | None = None,
    budget_usd: float = 0.5,
) -> dict[str, Any]:
    """Run Founder Mode and return a one-page markdown brief: verdict, competitors and
    weak points, improvements, a twist from a cleared blocker, first cheap experiment
    and kill criterion, with evidence links. With no idea, pass skills or interests and
    the engine analyses the old idea that best matches them."""
    if budget_usd <= 0:
        raise ToolError("invalid_input: budget_usd must be positive")
    profile = {
        "skills": (skills or [])[:MAX_LIST_ITEMS],
        "interests": (interests or [])[:MAX_LIST_ITEMS],
        "budget": budget,
        "time": time,
        "location": location or "",
    }
    if not idea.strip() and not (skills or interests):
        raise ToolError("invalid_input: pass an idea, or skills/interests to match old ideas to")
    result = _analysis(
        {"idea": _idea(idea) if idea.strip() else "", "mode": "founder", "budget_usd": budget_usd, "founder_profile": profile}
    )
    try:
        markdown = render_brief(result)
    except BriefError as exc:
        raise ToolError(f"provider_down: could not render brief ({exc})") from exc
    return {
        "run_id": result.get("run_id"),
        "demo": result.get("demo"),
        "verdict": (result.get("verdict") or {}).get("label"),
        "brief_markdown": markdown,
    }


@mcp.tool()
def check_wake_conditions(idea: str | None = None, run_id: str | None = None) -> dict[str, Any]:
    """Return the wake-up conditions (metric, threshold, current value, status, source)
    for a stored run (run_id) or a fresh analysis of an idea."""
    if run_id:
        if not RUN_ID.match(run_id):
            raise ToolError("invalid_input: run_id has unexpected characters")
        result = _call("GET", f"/v1/runs/{run_id}")
    elif idea:
        result = _analysis({"idea": _idea(idea), "mode": "verdict"})
    else:
        raise ToolError("invalid_input: pass idea or run_id")
    return {
        "run_id": result.get("run_id"),
        "idea": result.get("idea"),
        "demo": result.get("demo"),
        "verdict": (result.get("verdict") or {}).get("label"),
        "wake_conditions": result.get("wake_conditions") or [],
    }


@mcp.tool()
def trend_metrics(metric: str | None = None) -> dict[str, Any]:
    """List dated technology trend metrics (value, unit, as_of, source_url). Optional
    case-insensitive substring filter on the metric name."""
    payload = _call("GET", "/v1/metrics/trends")
    metrics = payload.get("metrics")
    if not isinstance(metrics, list):
        raise ToolError("provider_down: API response has no metrics list")
    if metric:
        needle = metric.lower()
        metrics = [m for m in metrics if isinstance(m, dict) and needle in str(m.get("metric", "")).lower()]
    return {"metrics": metrics}


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
