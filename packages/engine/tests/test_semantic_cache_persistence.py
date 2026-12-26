"""Semantic cache survives restarts via the Store, scoped to the embedder that wrote it (offline sqlite)."""

from __future__ import annotations

from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from too_early_engine.cache import SemanticCache
from too_early_engine.embeddings import HashEmbedder, ProviderEmbedder
from too_early_engine.semantic_store import SemanticStore, nearest_stmt
from too_early_engine.store import SemanticCacheRow, Store


def _store(tmp_path: Path) -> Store:
    store = Store(f"sqlite:///{tmp_path / 'sem.db'}")
    store.init()
    return store


def _provider(model: str, vec_for_alpha: list[float]) -> ProviderEmbedder:
    def handler(request: httpx.Request) -> httpx.Response:
        vec = vec_for_alpha if "alpha" in request.read().decode() else [0.0, 1.0, 0.0]
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": vec}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return ProviderEmbedder(base_url="http://emb.test/v1", model=model, api_key=None, dim=3, client=client)


def test_entry_survives_a_fresh_cache_instance(tmp_path: Path) -> None:
    store = _store(tmp_path)
    SemanticCache(backend=SemanticStore(store)).put("ns", "explain the cache", {"v": 1})
    reborn = SemanticCache(backend=SemanticStore(Store(f"sqlite:///{tmp_path / 'sem.db'}")))
    assert reborn._entries == []
    assert reborn.get("ns", "explain the cache") == {"v": 1}
    assert reborn.get("other-ns", "explain the cache") is None
    assert reborn.get("ns", "zzz qqq unrelated") is None


def test_rows_are_tied_to_embedder_name_and_never_cross_spaces(tmp_path: Path) -> None:
    store = _store(tmp_path)
    SemanticCache(_provider("model-a", [1.0, 0.0, 0.0]), threshold=0.99, backend=SemanticStore(store)).put("ns", "alpha", "A")
    with store.session() as s:
        row = s.scalars(select(SemanticCacheRow)).one()
        assert (row.embedder, row.dim, row.embedding) == ("provider:model-a", 3, [1.0, 0.0, 0.0])
    same = SemanticCache(_provider("model-a", [1.0, 0.0, 0.0]), threshold=0.99, backend=SemanticStore(store))
    swapped = SemanticCache(_provider("model-b", [1.0, 0.0, 0.0]), threshold=0.99, backend=SemanticStore(store))
    hashed = SemanticCache(HashEmbedder(), backend=SemanticStore(store))
    assert same.get("ns", "alpha again") == "A"
    assert swapped.get("ns", "alpha again") is None  # same vector, different embedder name
    assert hashed.get("ns", "alpha") is None


def test_put_upserts_and_expired_rows_are_ignored_and_pruned(tmp_path: Path) -> None:
    store = _store(tmp_path)
    backend = SemanticStore(store, ttl_s=-1)  # born expired
    SemanticCache(backend=backend).put("ns", "idea one", "old")
    assert SemanticCache(backend=backend).get("ns", "idea one") is None
    live = SemanticStore(store)
    cache = SemanticCache(backend=live)
    cache.put("ns", "idea two", "v1")
    cache.put("ns", "idea two", "v2")
    with store.session() as s:
        assert [r.value for r in s.scalars(select(SemanticCacheRow))] == ['"v2"']  # expired pruned, upserted once


def test_backend_failure_degrades_to_in_process_cache(tmp_path: Path) -> None:
    class Broken:
        def lookup(self, *_: object) -> object:
            raise RuntimeError("db down")

        def save(self, *_: object) -> None:
            raise RuntimeError("db down")

    cache = SemanticCache(backend=Broken())
    cache.put("ns", "alpha", "A")
    assert cache.get("ns", "alpha") == "A"  # in-process hit still works
    assert cache.get("ns", "never stored text") is None
    assert cache.backend_errors == 2


def test_postgres_query_ranks_by_pgvector_cosine_distance() -> None:
    sql = str(nearest_stmt("ns", "provider:m", [0.1, 0.2, 0.3], 0.0).compile(dialect=postgresql.dialect()))
    assert "semantic_cache.embedding <=>" in sql
    assert "ORDER BY distance" in sql and "LIMIT" in sql
    assert "semantic_cache.embedder =" in sql and "semantic_cache.dim =" in sql
