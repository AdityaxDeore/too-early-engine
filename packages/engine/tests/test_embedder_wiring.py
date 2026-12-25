"""make_embedder selection and ProviderEmbedder behaviour, fully offline (httpx.MockTransport)."""

import json

import httpx
import pytest

from too_early_engine.config import Settings
from too_early_engine.embeddings import HashEmbedder, ProviderEmbedder, make_embedder
from too_early_engine.pipeline import Engine

PROXY_VARS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY")


@pytest.fixture(autouse=True)
def _no_ambient_proxy(monkeypatch):
    for name in PROXY_VARS:
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)


FULL = {
    "EMBEDDING_BASE_URL": "http://emb.test/v1/",
    "EMBEDDING_MODEL": "m",
    "EMBEDDING_DIM": "3",
    "EMBEDDING_API_KEY": "k",
}


def test_default_and_partial_config_use_hash():
    assert isinstance(make_embedder(Settings.from_env({})), HashEmbedder)
    for missing in FULL:
        env = {k: v for k, v in FULL.items() if k != missing and k != "EMBEDDING_API_KEY"}
        if missing != "EMBEDDING_API_KEY":
            assert isinstance(make_embedder(Settings.from_env(env)), HashEmbedder)


def test_bad_dim_uses_hash():
    assert isinstance(make_embedder(Settings.from_env({**FULL, "EMBEDDING_DIM": "abc"})), HashEmbedder)


def test_full_config_builds_provider_and_demo_mode_overrides():
    emb = make_embedder(Settings.from_env(FULL))
    assert isinstance(emb, ProviderEmbedder) and emb.dim == 3 and emb.name == "provider:m"
    assert isinstance(make_embedder(Settings.from_env({**FULL, "DEMO_MODE": "true"})), HashEmbedder)


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_provider_embedder_orders_by_index_and_sends_auth():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["auth"] = str(req.url), req.headers["authorization"]
        data = [{"index": 1, "embedding": [0, 1, 0]}, {"index": 0, "embedding": [1, 0, 0]}]
        return httpx.Response(200, json={"data": data})

    emb = ProviderEmbedder(base_url="http://emb.test/v1/", model="m", api_key="k", dim=3, client=_client(handler))
    assert emb.embed(["a", "b"]) == [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
    assert seen == {"url": "http://emb.test/v1/embeddings", "auth": "Bearer k"}


def test_provider_embedder_falls_back_on_failure_and_count_mismatch():
    fail = ProviderEmbedder(
        base_url="http://x", model="m", api_key=None, dim=8, client=_client(lambda r: httpx.Response(500))
    )
    assert fail.embed(["hello"]) == HashEmbedder(8).embed(["hello"])
    short = ProviderEmbedder(
        base_url="http://x",
        model="m",
        api_key=None,
        dim=8,
        client=_client(lambda r: httpx.Response(200, json={"data": [{"index": 0, "embedding": [1]}]})),
    )
    assert short.embed(["a", "b"]) == HashEmbedder(8).embed(["a", "b"])


def test_engine_retriever_uses_configured_embedder(monkeypatch):
    def handler(req: httpx.Request) -> httpx.Response:
        n = len(json.loads(req.content)["input"])
        return httpx.Response(200, json={"data": [{"index": i, "embedding": [1.0, 0.0, 0.0]} for i in range(n)]})

    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler)))
    engine = Engine(Settings.from_env(FULL))
    assert isinstance(engine.retriever.embedder, ProviderEmbedder)
    assert len(engine.retriever._vectors[0]) == 3
    assert Engine(Settings.from_env({})).retriever.embedder.name == "hash-embed-v1"
