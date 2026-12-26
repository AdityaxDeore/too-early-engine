"""Key-value backends (memory / Redis) plus exact and semantic caches."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from .embeddings import Embedder, HashEmbedder, cosine

log = logging.getLogger(__name__)


class KV(Protocol):
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str, ttl_s: int) -> None: ...
    def incr(self, key: str, ttl_s: int) -> int: ...


class MemoryKV:
    """Thread-safe LRU dict with per-key expiry."""

    def __init__(self, max_items: int = 4096) -> None:
        self._data: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._max = max_items
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            if item[0] < time.monotonic():
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return item[1]

    def set(self, key: str, value: str, ttl_s: int) -> None:
        with self._lock:
            self._data[key] = (time.monotonic() + ttl_s, value)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)

    def incr(self, key: str, ttl_s: int) -> int:
        with self._lock:
            now = time.monotonic()
            expiry, raw = self._data.get(key, (now + ttl_s, "0"))
            if expiry < now:
                expiry, raw = now + ttl_s, "0"
            value = int(raw) + 1
            self._data[key] = (expiry, str(value))
            return value


class RedisKV:
    def __init__(self, url: str) -> None:
        import redis  # optional dependency

        self._r = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1.0)
        self._r.ping()

    def get(self, key: str) -> str | None:
        value = self._r.get(key)
        return value if isinstance(value, str) else None

    def set(self, key: str, value: str, ttl_s: int) -> None:
        self._r.set(key, value, ex=ttl_s)

    def incr(self, key: str, ttl_s: int) -> int:
        pipe = self._r.pipeline()
        pipe.incr(key)
        pipe.expire(key, ttl_s, nx=True)
        value, _ = pipe.execute()
        return int(value)


def make_kv(redis_url: str | None) -> KV:
    """Redis when reachable, else in-process memory (never fails startup)."""
    if redis_url:
        try:
            return RedisKV(redis_url)
        except Exception as exc:  # noqa: BLE001 - any redis/import failure falls back
            log.warning("redis unavailable (%s); using in-memory cache", type(exc).__name__)
    return MemoryKV()


def cache_key(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


class ExactCache:
    def __init__(self, kv: KV, prefix: str = "tee:llm:", ttl_s: int = 7 * 24 * 3600) -> None:
        self.kv, self.prefix, self.ttl_s = kv, prefix, ttl_s

    def get(self, key: str) -> Any | None:
        raw = self.kv.get(self.prefix + key)
        return json.loads(raw) if raw else None

    def put(self, key: str, value: Any) -> None:
        self.kv.set(self.prefix + key, json.dumps(value), self.ttl_s)


class SemanticBackend(Protocol):
    """Durable store for semantic entries; vectors are scoped by embedder name."""

    def lookup(self, namespace: str, embedder: str, vec: Sequence[float], threshold: float) -> Any | None: ...
    def save(self, namespace: str, embedder: str, text: str, vec: Sequence[float], value: Any) -> None: ...


@dataclass
class _SemanticEntry:
    namespace: str
    vector: Sequence[float]
    value: Any


class SemanticCache:
    """Nearest-neighbour cache over prompt embeddings within a namespace."""

    def __init__(
        self,
        embedder: Embedder | None = None,
        threshold: float = 0.97,
        max_items: int = 512,
        backend: SemanticBackend | None = None,
    ) -> None:
        self.embedder = embedder or HashEmbedder()
        self.backend = backend
        self.threshold, self.max_items = threshold, max_items
        self._entries: list[_SemanticEntry] = []
        self._lock = threading.Lock()
        self.skipped = 0  # lookups/stores skipped because the provider embedder fell back
        self.backend_errors = 0  # durable-store failures; the in-process cache keeps working

    def _embed(self, text: str) -> list[float] | None:
        """Embed one prompt; None when a provider embedder fell back to hash vectors.

        Fallback vectors live in a different space than provider vectors, so they must
        neither be stored nor compared. Embedders offering `embed_checked` report the
        fallback per call, so provider requests run concurrently with no global lock.
        """
        checked = getattr(self.embedder, "embed_checked", None)
        vectors: list[list[float]]
        if checked is not None:
            vectors, fell_back = checked([text])
        else:
            vectors, fell_back = self.embedder.embed([text]), False
        if fell_back:
            with self._lock:
                self.skipped += 1
            return None
        return vectors[0]

    async def aget(self, namespace: str, text: str) -> Any | None:
        """Async lookup: the (possibly network-bound) embed runs off the event loop."""
        return await asyncio.to_thread(self.get, namespace, text)

    async def aput(self, namespace: str, text: str, value: Any) -> None:
        await asyncio.to_thread(self.put, namespace, text, value)

    def get(self, namespace: str, text: str) -> Any | None:
        vec = self._embed(text)
        if vec is None:
            return None
        with self._lock:
            best, best_sim = None, self.threshold
            for entry in self._entries:
                if entry.namespace != namespace:
                    continue
                sim = cosine(vec, entry.vector)
                if sim >= best_sim:
                    best, best_sim = entry, sim
            if best:
                return best.value
        if self.backend is None:
            return None
        try:
            return self.backend.lookup(namespace, self.embedder.name, vec, self.threshold)
        except Exception:  # noqa: BLE001 - a broken DB must degrade to a miss, not fail the request
            self.backend_errors += 1
            log.warning("semantic cache backend lookup failed", exc_info=True)
            return None

    def put(self, namespace: str, text: str, value: Any) -> None:
        vec = self._embed(text)
        if vec is None:
            return
        with self._lock:
            self._entries.append(_SemanticEntry(namespace, vec, value))
            if len(self._entries) > self.max_items:
                self._entries.pop(0)
        if self.backend is None:
            return
        try:
            self.backend.save(namespace, self.embedder.name, text, vec, value)
        except Exception:  # noqa: BLE001 - persistence is best-effort
            self.backend_errors += 1
            log.warning("semantic cache backend save failed", exc_info=True)
