"""SSRF-safe JSON fetcher: fixed host allowlist, retries with backoff, disk cache.

Only hosts in ALLOWED_HOSTS can be contacted; callers pass a path, never a URL,
so user input can never redirect a request elsewhere. Redirects are disabled.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Mapping

import httpx

ALLOWED_HOSTS = frozenset({"api.openalex.org", "search.patentsview.org"})
DEFAULT_CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
# Query/header names whose values must never reach the cache key or disk.
SECRET_PARAMS = frozenset({"api_key", "x-api-key"})


class IngestError(RuntimeError):
    """Raised when a source cannot be fetched after retries."""


class SafeJsonClient:
    def __init__(
        self,
        host: str,
        *,
        headers: Mapping[str, str] | None = None,
        cache_dir: Path | None = None,
        use_cache: bool = True,
        retries: int = 3,
        backoff_s: float = 0.5,
        timeout_s: float = 20.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if host not in ALLOWED_HOSTS:
            raise ValueError(f"host not allowlisted: {host!r}")
        self.host = host
        self.cache_dir = cache_dir or Path(os.environ.get("TOO_EARLY_CACHE_DIR", DEFAULT_CACHE_DIR))
        self.use_cache = use_cache
        self.retries = retries
        self.backoff_s = backoff_s
        self._sleep = sleep
        self._client = httpx.Client(
            base_url=f"https://{host}",
            headers={"User-Agent": "too-early-engine-ingest/0.1", **(headers or {})},
            timeout=timeout_s,
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "SafeJsonClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _cache_path(self, path: str, params: Mapping[str, Any]) -> Path:
        public = {k: v for k, v in sorted(params.items()) if k.lower() not in SECRET_PARAMS}
        key = json.dumps([self.host, path, public], sort_keys=True, default=str)
        digest = hashlib.sha256(key.encode()).hexdigest()
        return self.cache_dir / self.host / f"{digest}.json"

    def get_json(self, path: str, params: Mapping[str, Any] | None = None) -> Any:
        if not path.startswith("/") or "//" in path or ".." in path:
            raise ValueError(f"invalid API path: {path!r}")
        params = dict(params or {})
        cache_file = self._cache_path(path, params)
        if self.use_cache and cache_file.exists():
            return json.loads(cache_file.read_text())

        data = self._fetch_with_retries(path, params)
        if self.use_cache:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(data))
        return data

    def _fetch_with_retries(self, path: str, params: dict[str, Any]) -> Any:
        last_error = "unknown error"
        for attempt in range(self.retries + 1):
            try:
                response = self._client.get(path, params=params)
            except httpx.TransportError as exc:
                last_error = f"transport error: {type(exc).__name__}"
            else:
                if response.url.host != self.host:
                    raise IngestError("response host mismatch")
                if response.status_code == 200:
                    return response.json()
                if response.status_code not in RETRY_STATUS:
                    raise IngestError(f"{self.host} returned HTTP {response.status_code}")
                last_error = f"HTTP {response.status_code}"
            if attempt < self.retries:
                self._sleep(self.backoff_s * (2**attempt))
        raise IngestError(f"{self.host} failed after {self.retries + 1} tries: {last_error}")
