"""Fake Too Early API on a local port, serving the shared AnalysisResult fixture."""

from __future__ import annotations

import json
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

FIXTURE = Path(__file__).parents[2] / "tests" / "fixtures" / "analysis_founder.json"
TRENDS = {"metrics": [
    {"metric": "panel cost", "value": 1, "unit": "fixture", "as_of": "2026-01-01",
     "source_url": "https://example.com/metric-cost"},
    {"metric": "battery density", "value": 2, "unit": "fixture", "as_of": "2026-01-01",
     "source_url": "https://example.com/metric-battery"},
]}


class FakeApi(BaseHTTPRequestHandler):
    requests: list[dict[str, Any]] = []

    def log_message(self, *args: Any) -> None:  # silence test output
        return

    def _send(self, status: int, payload: Any) -> None:
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        FakeApi.requests.append({"method": "GET", "path": self.path, "auth": self.headers.get("Authorization")})
        if self.path == "/v1/metrics/trends":
            self._send(200, TRENDS)
        elif self.path.startswith("/v1/runs/"):
            self._send(200, json.loads(FIXTURE.read_text()))
        else:
            self._send(404, {"error": {"code": "invalid_input", "message": "not found"}})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeApi.requests.append({"method": "POST", "path": self.path, "body": body})
        idea = body.get("idea", "")
        if idea == "trigger budget":
            self._send(402, {"error": {"code": "budget_exceeded", "message": "over cap"}})
        elif idea == "trigger html":
            self._send(500, b"<html>oops</html>")
        elif idea == "trigger shape":
            self._send(200, {"unexpected": True})
        else:
            self._send(200, json.loads(FIXTURE.read_text()) | {"mode": body.get("mode")})


@pytest.fixture
def fake_api(monkeypatch: pytest.MonkeyPatch) -> Iterator[type[FakeApi]]:
    FakeApi.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeApi)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("TOO_EARLY_API_URL", f"http://127.0.0.1:{server.server_port}")
    yield FakeApi
    server.shutdown()
    server.server_close()


@pytest.fixture
def dead_api_url(monkeypatch: pytest.MonkeyPatch) -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("TOO_EARLY_API_URL", url)
    return url


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
