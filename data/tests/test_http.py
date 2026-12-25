import json
from pathlib import Path

import httpx
import pytest

from data.ingest.http import IngestError, SafeJsonClient


def _client(handler, tmp_path: Path, **kw) -> SafeJsonClient:
    return SafeJsonClient(
        "api.openalex.org", cache_dir=tmp_path, transport=httpx.MockTransport(handler),
        sleep=lambda _s: None, **kw,
    )


def test_rejects_non_allowlisted_host() -> None:
    with pytest.raises(ValueError):
        SafeJsonClient("evil.example.com")


@pytest.mark.parametrize("path", ["works", "//evil.com/x", "/../etc", "/a//b"])
def test_rejects_bad_paths(tmp_path: Path, path: str) -> None:
    client = _client(lambda r: httpx.Response(200, json={}), tmp_path)
    with pytest.raises(ValueError):
        client.get_json(path)


def test_retries_then_succeeds(tmp_path: Path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(503) if len(calls) < 3 else httpx.Response(200, json={"ok": True})

    assert _client(handler, tmp_path, retries=3).get_json("/works") == {"ok": True}
    assert len(calls) == 3


def test_gives_up_after_retries(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(IngestError, match="3 tries"):
        _client(handler, tmp_path, retries=2).get_json("/works")


def test_non_retryable_status_fails_fast(tmp_path: Path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(403)

    with pytest.raises(IngestError, match="403"):
        _client(handler, tmp_path).get_json("/works")
    assert len(calls) == 1


def test_redirects_not_followed(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://evil.example.com/"})

    with pytest.raises(IngestError, match="302"):
        _client(handler, tmp_path).get_json("/works")


def test_cache_hit_skips_network_and_never_stores_secret(tmp_path: Path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, json={"n": 1})

    client = _client(handler, tmp_path)
    params = {"search": "glasses", "api_key": "SECRET123"}
    assert client.get_json("/works", params) == {"n": 1}
    assert client.get_json("/works", {**params, "api_key": "OTHER"}) == {"n": 1}
    assert len(calls) == 1
    files = list(tmp_path.rglob("*.json"))
    assert len(files) == 1
    assert "SECRET" not in files[0].read_text() and "SECRET" not in files[0].name
    assert json.loads(files[0].read_text()) == {"n": 1}
