"""Cross-component checks against a real HTTP server: MCP client <-> API auth, and contract docs <-> error codes."""

from __future__ import annotations

import socket
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from app.errors import STATUS
from app.main import create_app
from too_early_engine import Settings

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins" / "mcp-server"))
from too_early_mcp.client import ApiClient, ApiError  # noqa: E402

KEY = "live-test-key-0123456789"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def base_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    tmp = tmp_path_factory.mktemp("live")
    settings = Settings(
        database_url=f"sqlite:///{tmp / 'live.db'}",
        force_demo=True,
        require_api_key=True,
        api_keys=(KEY,),
        rate_limit_per_min=1000,
    )
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "uvicorn did not start"
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def test_mcp_client_bearer_key_is_accepted_by_the_real_api(base_url: str) -> None:
    result = ApiClient(base_url, KEY, 30).post("/v1/analyze", {"idea": "smart glasses for navigation", "mode": "verdict"})
    assert result["demo"] is True and result["verdict"]["label"] == "too_early"
    assert any(b["status"] != "unknown" and b["evidence"] for b in result["blockers"])


def test_mcp_client_without_key_gets_a_structured_unauthorized(base_url: str) -> None:
    with pytest.raises(ApiError) as err:
        ApiClient(base_url, None, 30).post("/v1/analyze", {"idea": "smart glasses for navigation"})
    assert err.value.code == "unauthorized" and err.value.status == 401


def test_every_error_code_is_documented_in_the_contract() -> None:
    errata = (ROOT / "docs" / "CONTRACTS.md").read_text().split("## v1.1 additive errata", 1)[1]
    flat = " ".join(errata.split())
    for code, status in STATUS.items():
        assert f"`{code}` {status}" in flat, f"{code} {status} missing from CONTRACTS.md errata"
