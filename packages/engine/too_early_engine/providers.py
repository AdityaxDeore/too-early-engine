"""LLM providers over httpx: Anthropic, OpenAI-compatible, Gemini."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import httpx

DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=5.0)


@dataclass(frozen=True)
class Completion:
    text: str
    tokens_in: int
    tokens_out: int
    model: str
    provider: str


class ProviderError(Exception):
    def __init__(self, provider: str, message: str, status: int | None = None) -> None:
        super().__init__(f"{provider}: {message}")
        self.provider, self.status = provider, status


class Provider(Protocol):
    name: str

    async def complete(self, *, model: str, system: str, prompt: str, max_tokens: int) -> Completion: ...


async def _post(client: httpx.AsyncClient, provider: str, url: str, **kwargs: Any) -> dict[str, Any]:
    try:
        resp = await client.post(url, **kwargs)
    except httpx.HTTPError as exc:
        raise ProviderError(provider, f"transport error: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        raise ProviderError(provider, f"HTTP {resp.status_code}", resp.status_code)
    try:
        data = resp.json()
    except ValueError as exc:
        raise ProviderError(provider, "non-JSON response") from exc
    if not isinstance(data, dict):
        raise ProviderError(provider, "unexpected response shape")
    return data


class _HttpProvider:
    """Holds an injected client, or creates one lazily on first call."""

    def __init__(self, client: httpx.AsyncClient | None) -> None:
        self._injected = client
        self._lazy: httpx.AsyncClient | None = None

    @property
    def _client(self) -> httpx.AsyncClient:
        if self._injected is not None:
            return self._injected
        if self._lazy is None:
            self._lazy = httpx.AsyncClient(timeout=DEFAULT_TIMEOUT)
        return self._lazy


class AnthropicProvider(_HttpProvider):
    name = "anthropic"
    url = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str, client: httpx.AsyncClient | None = None) -> None:
        self._key = api_key
        super().__init__(client)

    async def complete(self, *, model: str, system: str, prompt: str, max_tokens: int) -> Completion:
        data = await _post(
            self._client,
            self.name,
            self.url,
            headers={"x-api-key": self._key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={
                "model": model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
                # Short structured extraction: keep adaptive thinking cheap.
                "output_config": {"effort": "low"},
            },
        )
        try:
            text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
            usage = data.get("usage", {})
            return Completion(text, int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0)), model, self.name)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ProviderError(self.name, "malformed response") from exc


class OpenAICompatProvider(_HttpProvider):
    """OpenAI, NVIDIA NIM and Ollama all speak /chat/completions."""

    def __init__(self, name: str, base_url: str, api_key: str | None, client: httpx.AsyncClient | None = None) -> None:
        self.name = name
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        super().__init__(client)

    async def complete(self, *, model: str, system: str, prompt: str, max_tokens: int) -> Completion:
        data = await _post(
            self._client,
            self.name,
            self._url,
            headers=self._headers,
            json={
                "model": model,
                "max_tokens": max_tokens,
                "temperature": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            },
        )
        try:
            text = data["choices"][0]["message"]["content"] or ""
            usage = data.get("usage") or {}
            return Completion(
                text, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), model, self.name
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(self.name, "malformed response") from exc


class GeminiProvider(_HttpProvider):
    name = "gemini"
    base = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, api_key: str, client: httpx.AsyncClient | None = None) -> None:
        self._key = api_key
        super().__init__(client)

    async def complete(self, *, model: str, system: str, prompt: str, max_tokens: int) -> Completion:
        data = await _post(
            self._client,
            self.name,
            f"{self.base}/{model}:generateContent",
            headers={"x-goog-api-key": self._key},
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0},
            },
        )
        try:
            parts = data["candidates"][0]["content"]["parts"]
            usage = data.get("usageMetadata", {})
            return Completion(
                "".join(p.get("text", "") for p in parts),
                int(usage.get("promptTokenCount", 0)),
                int(usage.get("candidatesTokenCount", 0)),
                model,
                self.name,
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(self.name, "malformed response") from exc


OPENAI_BASE = "https://api.openai.com/v1"
NVIDIA_BASE = "https://integrate.api.nvidia.com/v1"
