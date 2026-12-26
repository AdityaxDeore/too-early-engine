"""SemanticCache uses the configured embedder, off the event loop, and never mixes vector spaces."""

from __future__ import annotations

import asyncio
import threading

import httpx
from too_early_engine.cache import SemanticCache
from too_early_engine.config import Settings
from too_early_engine.embeddings import HashEmbedder, ProviderEmbedder
from too_early_engine.router import ModelRouter

ENV = {"EMBEDDING_BASE_URL": "http://emb.test/v1", "EMBEDDING_MODEL": "m", "EMBEDDING_DIM": "3"}


def _provider(handler) -> ProviderEmbedder:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return ProviderEmbedder(base_url="http://emb.test/v1", model="m", api_key=None, dim=3, client=client)


def _ok(request: httpx.Request) -> httpx.Response:
    text = request.read().decode()
    vec = [1.0, 0.0, 0.0] if "alpha" in text else [0.0, 1.0, 0.0]
    return httpx.Response(200, json={"data": [{"index": 0, "embedding": vec}]})


def test_from_settings_wires_configured_embedder(monkeypatch) -> None:
    for var in ("ALL_PROXY", "all_proxy", "HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy"):
        monkeypatch.delenv(var, raising=False)
    router = ModelRouter.from_settings(Settings.from_env(ENV))
    assert isinstance(router.semantic.embedder, ProviderEmbedder)
    assert isinstance(ModelRouter.from_settings(Settings.from_env({})).semantic.embedder, HashEmbedder)


def test_provider_vectors_drive_hits_and_misses() -> None:
    cache = SemanticCache(_provider(_ok), threshold=0.99)
    cache.put("ns", "alpha one", "A")
    assert cache.get("ns", "alpha two") == "A"  # same provider vector
    assert cache.get("ns", "beta") is None  # orthogonal provider vector


def test_fallback_vectors_are_never_stored_or_compared() -> None:
    def fail(_: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    cache = SemanticCache(_provider(fail))
    cache.put("ns", "alpha", "A")
    assert cache.get("ns", "alpha") is None
    assert cache._entries == [] and cache.skipped == 2


def test_async_api_embeds_in_worker_thread() -> None:
    seen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(threading.get_ident())
        return _ok(request)

    cache = SemanticCache(_provider(handler))

    async def run() -> tuple[object, int]:
        await cache.aput("ns", "alpha", "A")
        return await cache.aget("ns", "alpha"), threading.get_ident()

    value, loop_thread = asyncio.run(run())
    assert value == "A"
    assert seen and loop_thread not in seen


def test_hash_default_is_deterministic_across_instances() -> None:
    a, b = SemanticCache(), SemanticCache()
    a.put("ns", "explain the cache", "X")
    b.put("ns", "explain the cache", "X")
    assert a._entries[0].vector == b._entries[0].vector
    assert a.get("ns", "explain the cache") == "X"


def test_concurrent_embeds_overlap_and_attribute_fallback_per_call() -> None:
    barrier = threading.Barrier(3, timeout=5)

    def handler(request: httpx.Request) -> httpx.Response:
        if "bad" in request.read().decode():
            return httpx.Response(500)
        barrier.wait()  # deadlocks (BrokenBarrierError) if provider calls are serialized
        return _ok(request)

    cache = SemanticCache(_provider(handler))
    results: dict[str, object] = {}

    def work(name: str) -> None:
        results[name] = cache.put("ns", name, name)

    threads = [threading.Thread(target=work, args=(n,)) for n in ("alpha1", "alpha2", "alpha3", "bad")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert len(cache._entries) == 3  # the failing call is skipped, others unaffected
    assert cache.skipped == 1
