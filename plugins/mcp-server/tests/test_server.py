from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest
from mcp import Client, StdioServerParameters
from mcp.types import CallToolResult

from too_early_mcp.server import mcp

pytestmark = pytest.mark.anyio
PLUGINS = Path(__file__).parents[2]


def _text(result: CallToolResult) -> str:
    return " ".join(getattr(c, "text", "") for c in result.content)


async def _call(name: str, args: dict[str, Any]) -> CallToolResult:
    async with Client(mcp) as client:
        return await client.call_tool(name, args)


async def test_lists_four_tools() -> None:
    async with Client(mcp) as client:
        tools = {t.name for t in (await client.list_tools()).tools}
    assert tools == {"analyze_idea", "founder_brief", "check_wake_conditions", "trend_metrics"}


async def test_analyze_idea_returns_api_shape(fake_api: Any) -> None:
    result = await _call("analyze_idea", {"idea": "  solar   backpack "})
    assert not result.is_error
    data = result.structured_content
    assert data["run_id"] == "00000000-0000-4000-8000-000000000001"
    assert {"verdict", "attempts", "blockers", "cost_panel", "trace"} <= data.keys()
    assert fake_api.requests[-1]["body"] == {"idea": "solar backpack", "mode": "verdict", "budget_usd": 0.5}


async def test_founder_brief_renders_markdown(fake_api: Any) -> None:
    result = await _call("founder_brief", {"idea": "solar backpack", "skills": ["hardware"], "location": "Pune"})
    assert not result.is_error
    data = result.structured_content
    assert data["demo"] is True and data["verdict"] == "almost"
    assert data["brief_markdown"].startswith("# Founder brief:")
    sent = fake_api.requests[-1]["body"]
    assert sent["mode"] == "founder"
    assert sent["founder_profile"] == {"skills": ["hardware"], "interests": [], "budget": "low",
                                       "time": "weeks", "location": "Pune"}


async def test_founder_brief_without_idea_matches_profile(fake_api: Any) -> None:
    result = await _call("founder_brief", {"interests": ["wearables"]})
    assert not result.is_error
    assert fake_api.requests[-1]["body"]["idea"] == ""
    assert fake_api.requests[-1]["body"]["founder_profile"]["interests"] == ["wearables"]
    empty = await _call("founder_brief", {})
    assert empty.is_error and "skills/interests" in _text(empty)


async def test_wake_conditions_by_run_id(fake_api: Any) -> None:
    result = await _call("check_wake_conditions", {"run_id": "00000000-0000-4000-8000-000000000001"})
    data = result.structured_content
    assert data["wake_conditions"][0]["status"] == "near"
    assert fake_api.requests[-1]["path"] == "/v1/runs/00000000-0000-4000-8000-000000000001"


async def test_wake_conditions_by_idea(fake_api: Any) -> None:
    result = await _call("check_wake_conditions", {"idea": "solar backpack"})
    assert result.structured_content["verdict"] == "almost"
    assert fake_api.requests[-1]["path"] == "/v1/analyze"


async def test_wake_conditions_input_checks(fake_api: Any) -> None:
    assert (await _call("check_wake_conditions", {})).is_error
    bad = await _call("check_wake_conditions", {"run_id": "../admin"})
    assert bad.is_error and "invalid_input" in _text(bad)
    assert fake_api.requests == []


async def test_trend_metrics_filter(fake_api: Any) -> None:
    result = await _call("trend_metrics", {"metric": "BATTERY"})
    assert [m["metric"] for m in result.structured_content["metrics"]] == ["battery density"]


async def test_api_key_sent_as_bearer(fake_api: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOO_EARLY_API_KEY", "test-key")
    await _call("trend_metrics", {})
    assert fake_api.requests[-1]["auth"] == "Bearer test-key"


@pytest.mark.parametrize(
    ("idea", "expected"),
    [("trigger budget", "budget_exceeded: over cap"), ("trigger html", "HTTP 500"),
     ("trigger shape", "not an AnalysisResult"), ("", "must not be empty"), ("x" * 2001, "longer than")],
)
async def test_errors_surface_without_fabrication(fake_api: Any, idea: str, expected: str) -> None:
    result = await _call("analyze_idea", {"idea": idea})
    assert result.is_error
    assert expected in _text(result)
    assert result.structured_content is None


async def test_budget_and_profile_limits(fake_api: Any) -> None:
    bad = await _call("analyze_idea", {"idea": "solar backpack", "budget_usd": 0})
    assert bad.is_error and "budget_usd must be positive" in _text(bad)
    assert fake_api.requests == []
    await _call("founder_brief", {"idea": "solar backpack", "skills": [str(i) for i in range(25)]})
    assert len(fake_api.requests[-1]["body"]["founder_profile"]["skills"]) == 10


async def test_api_down_is_clear_error(dead_api_url: str) -> None:
    result = await _call("analyze_idea", {"idea": "solar backpack"})
    assert result.is_error
    text = _text(result)
    assert "provider_down" in text and dead_api_url in text and "No result was generated" in text


async def test_bad_api_url_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOO_EARLY_API_URL", "file:///etc/passwd")
    result = await _call("trend_metrics", {})
    assert result.is_error and "must be http(s)" in _text(result)


async def test_real_stdio_handshake(dead_api_url: str) -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "too_early_mcp.server"],
        env={**os.environ, "PYTHONPATH": os.pathsep.join([str(PLUGINS / "mcp-server"), str(PLUGINS)])},
    )
    async with Client(params) as client:
        assert len((await client.list_tools()).tools) == 4
        result = await client.call_tool("trend_metrics", {})
    assert result.is_error and "provider_down" in _text(result)
