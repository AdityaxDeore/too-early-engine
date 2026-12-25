"""Thin HTTP client for the Too Early Engine API (CONTRACTS v1).

Never fabricates: every failure becomes an ``ApiError`` with a contract error
code, and callers turn that into an MCP error result.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

DEFAULT_API_URL = "http://localhost:8000"
DEFAULT_TIMEOUT_S = 120.0
MAX_ERROR_BODY = 500


class ApiError(Exception):
    """An API call that did not produce a usable result."""

    def __init__(self, code: str, message: str, status: int | None = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.status = status


@dataclass(frozen=True)
class ApiClient:
    base_url: str
    api_key: str | None = None
    timeout_s: float = DEFAULT_TIMEOUT_S

    @classmethod
    def from_env(cls) -> ApiClient:
        base_url = os.environ.get("TOO_EARLY_API_URL", DEFAULT_API_URL).rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise ApiError("invalid_input", f"TOO_EARLY_API_URL must be http(s), got {base_url!r}")
        try:
            timeout_s = float(os.environ.get("TOO_EARLY_TIMEOUT_S", DEFAULT_TIMEOUT_S))
        except ValueError as exc:
            raise ApiError("invalid_input", "TOO_EARLY_TIMEOUT_S must be a number") from exc
        return cls(base_url, os.environ.get("TOO_EARLY_API_KEY") or None, timeout_s)

    def get(self, path: str) -> dict[str, Any]:
        return self._request("GET", path, None)

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", path, body)

    def _request(self, method: str, path: str, body: dict[str, Any] | None) -> dict[str, Any]:
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:  # noqa: S310 - scheme checked
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise _http_error(exc) from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            reason = getattr(exc, "reason", exc)
            raise ApiError(
                "provider_down",
                f"Too Early API unreachable at {self.base_url} ({reason}). "
                "Start it (see services/api) or set TOO_EARLY_API_URL. No result was generated.",
            ) from exc
        return _parse_object(raw)


def _parse_object(raw: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ApiError("provider_down", "API returned non-JSON output") from exc
    if not isinstance(payload, dict):
        raise ApiError("provider_down", "API returned JSON that is not an object")
    return payload


def _http_error(exc: urllib.error.HTTPError) -> ApiError:
    raw = exc.read()
    try:
        error = json.loads(raw).get("error", {})
        return ApiError(str(error["code"]), str(error["message"]), exc.code)
    except (ValueError, AttributeError, KeyError, TypeError):
        snippet = raw[:MAX_ERROR_BODY].decode("utf-8", "replace")
        return ApiError("provider_down", f"HTTP {exc.code}: {snippet}", exc.code)
