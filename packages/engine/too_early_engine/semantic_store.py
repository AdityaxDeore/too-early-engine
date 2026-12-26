"""Persistent semantic-cache backend over `Store`: pgvector on Postgres, JSON vectors elsewhere.

Rows are scoped by (namespace, embedder name, vector dimension), so vectors from
different embedders are never compared and a changed embedder simply misses.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Float, Select, delete, select

from .cache import cache_key
from .embeddings import cosine
from .store import SemanticCacheRow, Store

log = logging.getLogger(__name__)

TTL_S = 7 * 24 * 3600
MAX_SCAN = 512  # newest rows compared in Python when the DB cannot rank by distance


def _scope(namespace: str, embedder: str, dim: int, now: float) -> Select[Any]:
    return select(SemanticCacheRow).where(
        SemanticCacheRow.namespace == namespace,
        SemanticCacheRow.embedder == embedder,
        SemanticCacheRow.dim == dim,
        SemanticCacheRow.expires_at > now,
    )


def nearest_stmt(namespace: str, embedder: str, vec: Sequence[float], now: float) -> Select[Any]:
    """pgvector query: closest unexpired row by cosine distance (`<=>`), with that distance."""
    distance = SemanticCacheRow.embedding.op("<=>", return_type=Float)(list(vec)).label("distance")
    return _scope(namespace, embedder, len(vec), now).add_columns(distance).order_by(distance).limit(1)


class SemanticStore:
    def __init__(self, store: Store, ttl_s: int = TTL_S) -> None:
        self.store, self.ttl_s = store, ttl_s

    def lookup(self, namespace: str, embedder: str, vec: Sequence[float], threshold: float) -> Any | None:
        now = time.time()
        with self.store.session() as s:
            if self.store.dialect == "postgres" and self._has_pgvector():
                found = s.execute(nearest_stmt(namespace, embedder, vec, now)).first()
                hit: tuple[Any, ...] | None = tuple(found) if found is not None else None
                row = hit[0] if hit is not None and 1.0 - float(hit[1]) >= threshold else None
            else:
                stmt = _scope(namespace, embedder, len(vec), now).order_by(SemanticCacheRow.expires_at.desc())
                best, best_sim = None, threshold
                for cand in s.scalars(stmt.limit(MAX_SCAN)):
                    sim = cosine(vec, cand.embedding)
                    if sim >= best_sim:
                        best, best_sim = cand, sim
                row = best
            return json.loads(row.value) if row is not None else None

    def save(self, namespace: str, embedder: str, text: str, vec: Sequence[float], value: Any) -> None:
        now = time.time()
        key = cache_key(namespace, embedder, text)
        with self.store.session() as s, s.begin():
            s.execute(delete(SemanticCacheRow).where(SemanticCacheRow.expires_at <= now))
            row = s.get(SemanticCacheRow, key) or SemanticCacheRow(key=key, namespace=namespace, embedder=embedder)
            row.dim, row.embedding = len(vec), list(vec)
            row.value, row.expires_at = json.dumps(value), now + self.ttl_s
            s.add(row)

    @staticmethod
    def _has_pgvector() -> bool:
        try:
            import pgvector  # noqa: F401
        except ImportError:
            return False
        return True
