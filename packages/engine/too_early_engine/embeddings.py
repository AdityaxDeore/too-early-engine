"""Embedding providers: deterministic hash embeddings (offline) + provider interface."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from typing import Protocol

import httpx

from .config import Settings
from .text import tokenize


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return 0.0 if na == 0 or nb == 0 else dot / (na * nb)


class HashEmbedder:
    """Feature-hashing embedder: stemmed words + char trigrams, signed buckets.

    Deterministic across runs and machines (blake2b, not Python's salted hash),
    so demo mode and tests are reproducible with zero keys.
    """

    name = "hash-embed-v1"

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _bucket(self, feature: str) -> tuple[int, float]:
        digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        return value % self.dim, 1.0 if (value >> 63) & 1 else -1.0

    def embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in tokenize(text):
            idx, sign = self._bucket("w:" + token)
            vec[idx] += sign
            padded = f"#{token}#"
            for i in range(len(padded) - 2):
                idx, sign = self._bucket("c:" + padded[i : i + 3])
                vec[idx] += 0.5 * sign
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec] if norm else vec

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self.embed_one(t) for t in texts]


class ProviderEmbedder:
    """OpenAI-compatible /embeddings endpoint (OpenAI, NVIDIA, Ollama).

    Used only when keys are configured; any failure falls back to the hash
    embedder so retrieval never hard-fails.
    """

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None,
        dim: int,
        client: httpx.Client | None = None,
        fallback: Embedder | None = None,
    ) -> None:
        self.name = f"provider:{model}"
        self.dim = dim
        self._url = base_url.rstrip("/") + "/embeddings"
        self._model = model
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = client or httpx.Client(timeout=20.0)
        self._fallback = fallback or HashEmbedder(dim)
        self.last_used_fallback = False  # True when the latest embed() call returned fallback vectors
        self.fallback_calls = 0

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors, used_fallback = self.embed_checked(texts)
        self.last_used_fallback = used_fallback
        return vectors

    def embed_checked(self, texts: Sequence[str]) -> tuple[list[list[float]], bool]:
        """Embed and report whether this very call fell back; no shared state, safe to run concurrently."""
        try:
            resp = self._client.post(self._url, json={"model": self._model, "input": list(texts)}, headers=self._headers)
            resp.raise_for_status()
            rows = sorted(resp.json()["data"], key=lambda r: r["index"])
            vectors = [list(map(float, r["embedding"])) for r in rows]
            if len(vectors) != len(texts):
                raise ValueError("embedding count mismatch")
            return vectors, False
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            self.fallback_calls += 1
            return self._fallback.embed(texts), True


def make_embedder(settings: Settings) -> Embedder:
    """Provider embeddings only when fully configured and not in forced demo mode.

    Needs EMBEDDING_BASE_URL, EMBEDDING_MODEL and EMBEDDING_DIM (no defaults are
    guessed); otherwise the deterministic offline HashEmbedder is used.
    """
    if settings.force_demo or not (
        settings.embedding_base_url and settings.embedding_model and settings.embedding_dim > 0
    ):
        return HashEmbedder()
    return ProviderEmbedder(
        base_url=settings.embedding_base_url,
        model=settings.embedding_model,
        api_key=settings.embedding_api_key,
        dim=settings.embedding_dim,
    )
