"""API-key auth, fixed-window rate limiting, security headers, body-size limit, access log."""

from __future__ import annotations

import hmac
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from too_early_engine.cache import KV
from too_early_engine.store import Store, hash_secret

from .errors import ApiError, error_response

log = logging.getLogger("too_early.api")

MAX_BODY_BYTES = 16 * 1024
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def presented_key(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return request.headers.get("x-api-key") or None


class KeyChecker:
    """Accepts env-configured keys (compared by hash) or keys stored hashed in the DB."""

    def __init__(self, env_keys: tuple[str, ...], store: Store) -> None:
        self._env_hashes = [hash_secret(k) for k in env_keys]
        self._store = store

    def valid(self, raw: str) -> bool:
        digest = hash_secret(raw)
        if any(hmac.compare_digest(digest, h) for h in self._env_hashes):
            return True
        return self._store.verify_api_key(raw)


class RateLimiter:
    """Fixed one-minute window per identity, backed by Redis or in-process memory."""

    def __init__(self, kv: KV, per_minute: int) -> None:
        self.kv, self.per_minute = kv, per_minute

    def hit(self, identity: str) -> None:
        if self.per_minute <= 0:
            return
        window = int(time.time() // 60)
        count = self.kv.incr(f"tee:rl:{identity}:{window}", 61)
        if count > self.per_minute:
            retry = str(60 - int(time.time()) % 60)
            raise ApiError("rate_limited", f"limit is {self.per_minute} requests per minute", {"Retry-After": retry})


def identity(request: Request) -> str:
    key = presented_key(request)
    if key:
        return "key:" + hash_secret(key)[:16]
    return "ip:" + (request.client.host if request.client else "unknown")


Handler = Callable[[Request], Awaitable[Response]]


async def guard_middleware(request: Request, call_next: Handler) -> Response:
    """Body limit + security headers + one JSON access-log line per request."""
    started = time.perf_counter()
    request_id = uuid.uuid4().hex[:16]
    if request.method in {"POST", "PUT", "PATCH"}:
        length = request.headers.get("content-length")
        if length is None:
            response: Response = error_response("invalid_input", "Content-Length header required")
            response.status_code = 411
        elif not length.isdigit() or int(length) > MAX_BODY_BYTES:
            response = error_response("invalid_input", f"body larger than {MAX_BODY_BYTES} bytes")
            response.status_code = 413
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.url.path.startswith("/v1/"):
        response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Request-ID"] = request_id
    log.info(
        json.dumps(
            {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "latency_ms": int((time.perf_counter() - started) * 1000),
            }
        )
    )
    return response
