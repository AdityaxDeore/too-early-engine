"""Multi-model router: tiers, difficulty routing, fallback, budget, caches, JSON repair."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

import httpx
from pydantic import BaseModel, ValidationError

from .cache import KV, ExactCache, MemoryKV, SemanticBackend, SemanticCache, cache_key
from .config import Settings
from .embeddings import make_embedder
from .meter import BudgetExceeded, CallRecord, RunMeter
from .models import Tier
from .pricing import PriceTable
from .providers import (
    NVIDIA_BASE,
    OPENAI_BASE,
    AnthropicProvider,
    GeminiProvider,
    OpenAICompatProvider,
    Provider,
    ProviderError,
)
from .text import estimate_tokens

DEMO_MODEL = "demo-extractive"
LONG_CONTEXT_TOKENS = 3000
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class ProviderDown(Exception):
    """Every model in the fallback chain failed."""


@dataclass(frozen=True)
class ModelSpec:
    provider: str
    model: str


@dataclass
class LLMRequest:
    task: str
    tier: Tier
    system: str
    prompt: str
    schema: type[BaseModel]
    extractive: Callable[[], BaseModel]
    max_tokens: int = 600
    hard: bool = False


@dataclass(frozen=True)
class RouterResult:
    value: BaseModel
    source: Literal["model", "cache", "semantic_cache", "demo"]
    model: str


def extract_json(text: str) -> object:
    cleaned = _FENCE.sub("", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise json.JSONDecodeError("no JSON object found", cleaned, 0)
    return json.loads(cleaned[start : end + 1])


class DemoProvider:
    """No keys: run the agent's deterministic extractor over retrieved sources. Zero cost."""

    name = "demo"

    def run(self, req: LLMRequest) -> BaseModel:
        value = req.extractive()
        if not isinstance(value, req.schema):
            raise TypeError(f"extractor for {req.task} returned {type(value).__name__}")
        return value


class ModelRouter:
    def __init__(
        self,
        providers: Mapping[str, Provider],
        chains: Mapping[str, Sequence[ModelSpec]],
        prices: PriceTable | None = None,
        *,
        kv: KV | None = None,
        semantic: SemanticCache | None = None,
    ) -> None:
        self.providers = dict(providers)
        self.chains = {tier: list(specs) for tier, specs in chains.items()}
        self.prices = prices or PriceTable()
        self.exact = ExactCache(kv or MemoryKV())
        self.semantic = semantic or SemanticCache()
        self.demo_provider = DemoProvider()

    @property
    def demo(self) -> bool:
        return not self.providers

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        *,
        kv: KV | None = None,
        semantic_backend: SemanticBackend | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> ModelRouter:
        providers: dict[str, Provider] = {}
        if not settings.force_demo:
            if settings.anthropic_api_key:
                providers["anthropic"] = AnthropicProvider(settings.anthropic_api_key, client)
            if settings.openai_api_key:
                providers["openai"] = OpenAICompatProvider("openai", OPENAI_BASE, settings.openai_api_key, client)
            if settings.gemini_api_key:
                providers["gemini"] = GeminiProvider(settings.gemini_api_key, client)
            if settings.nvidia_api_key:
                providers["nvidia"] = OpenAICompatProvider("nvidia", NVIDIA_BASE, settings.nvidia_api_key, client)
            if settings.ollama_enabled and settings.ollama_base_url:
                base = settings.ollama_base_url.rstrip("/") + "/v1"
                providers["ollama"] = OpenAICompatProvider("ollama", base, None, client)
        return cls(
            providers,
            build_chains(providers, settings.models),
            PriceTable(settings.price_table_json),
            kv=kv,
            semantic=SemanticCache(make_embedder(settings), backend=semantic_backend),
        )

    # ---- routing ---------------------------------------------------------

    def route_tier(self, req: LLMRequest) -> Tier:
        """Difficulty routing: hard tasks or long contexts skip the small tier."""
        if req.tier == "small" and (req.hard or estimate_tokens(req.prompt) > LONG_CONTEXT_TOKENS):
            return "strong"
        return req.tier

    def chain_for(self, tier: Tier) -> list[tuple[Tier, ModelSpec]]:
        """Small escalates to strong on failure; strong/critic fall back within tier."""
        order: list[Tier] = ["small", "strong"] if tier == "small" else [tier]
        seen: set[ModelSpec] = set()
        chain: list[tuple[Tier, ModelSpec]] = []
        for t in order:
            for spec in self.chains.get(t, []):
                if spec not in seen:
                    seen.add(spec)
                    chain.append((t, spec))
        return chain

    def strong_equivalent(self, tokens_in: int, tokens_out: int) -> float:
        strong = self.chains.get("strong") or []
        return self.prices.cost(strong[0].provider, strong[0].model, tokens_in, tokens_out) if strong else 0.0

    # ---- execution -------------------------------------------------------

    async def complete_json(self, req: LLMRequest, meter: RunMeter) -> RouterResult:
        if self.demo:
            value = self.demo_provider.run(req)
            meter.add(CallRecord(req.task, "demo", DEMO_MODEL, req.tier))
            return RouterResult(value, "demo", DEMO_MODEL)

        tier = self.route_tier(req)
        namespace = f"{req.task}:{req.schema.__name__}:{tier}"
        key = cache_key(namespace, req.system, req.prompt)
        for source in ("cache", "semantic_cache"):
            cached = self.exact.get(key) if source == "cache" else await self.semantic.aget(namespace, req.prompt)
            if cached is not None:
                try:
                    value = req.schema.model_validate(cached["value"])
                except (ValidationError, KeyError, TypeError):
                    continue
                meter.add(
                    CallRecord(req.task, cached["provider"], cached["model"], tier, cache_hit=True, saved_usd=cached["strong_cost"])
                )
                return RouterResult(value, source, cached["model"])

        budget_blocked = False
        for spec_tier, spec in self.chain_for(tier):
            try:
                value, record = await self._call_validated(req, spec, spec_tier, meter)
            except BudgetExceeded:
                budget_blocked = True
                continue
            except ProviderError:
                continue
            entry = {
                "value": value.model_dump(mode="json"),
                "provider": spec.provider,
                "model": spec.model,
                "strong_cost": self.strong_equivalent(record.tokens_in, record.tokens_out),
            }
            self.exact.put(key, entry)
            await self.semantic.aput(namespace, req.prompt, entry)
            return RouterResult(value, "model", spec.model)
        if budget_blocked:
            raise BudgetExceeded(f"no model in the {tier} chain fits the remaining budget")
        raise ProviderDown(f"all providers failed for {req.task}")

    async def _call_validated(
        self, req: LLMRequest, spec: ModelSpec, tier: Tier, meter: RunMeter
    ) -> tuple[BaseModel, CallRecord]:
        """One call plus at most one repair retry on invalid JSON/schema."""
        schema = json.dumps(req.schema.model_json_schema(), separators=(",", ":"))
        system = f"{req.system}\nReply with ONLY one JSON object matching this JSON Schema:\n{schema}"
        prompt = req.prompt
        last_error = ""
        for attempt in range(2):
            record, text = await self._call(req.task, spec, tier, system, prompt, req.max_tokens, meter)
            try:
                return req.schema.model_validate(extract_json(text)), record
            except (json.JSONDecodeError, ValidationError) as exc:
                last_error = str(exc)[:500]
            if attempt == 0:
                prompt = (
                    f"{req.prompt}\n\nYour previous reply failed validation:\n{last_error}\n"
                    "Return ONLY the corrected JSON object."
                )
        raise ProviderError(spec.provider, f"invalid structured output after repair: {last_error[:120]}")

    async def _call(
        self, task: str, spec: ModelSpec, tier: Tier, system: str, prompt: str, max_tokens: int, meter: RunMeter
    ) -> tuple[CallRecord, str]:
        provider = self.providers[spec.provider]
        estimate = self.prices.cost(spec.provider, spec.model, estimate_tokens(system + prompt), max_tokens)
        meter.check(estimate)
        _, known = self.prices.lookup(spec.provider, spec.model)
        started = time.perf_counter()
        try:
            completion = await provider.complete(model=spec.model, system=system, prompt=prompt, max_tokens=max_tokens)
        except ProviderError as exc:
            meter.add(
                CallRecord(task, spec.provider, spec.model, tier, ok=False, error=str(exc),
                           latency_ms=int((time.perf_counter() - started) * 1000), price_known=known)
            )
            raise
        cost = self.prices.cost(spec.provider, spec.model, completion.tokens_in, completion.tokens_out)
        saved = max(0.0, self.strong_equivalent(completion.tokens_in, completion.tokens_out) - cost)
        record = CallRecord(
            task, spec.provider, spec.model, tier, completion.tokens_in, completion.tokens_out, cost,
            int((time.perf_counter() - started) * 1000), saved_usd=saved, price_known=known,
        )
        meter.add(record)
        return record, completion.text


PROVIDER_ORDER = {
    "small": ("anthropic", "gemini", "openai", "nvidia", "ollama"),
    "strong": ("anthropic", "openai", "gemini", "nvidia", "ollama"),
}


def build_chains(providers: Mapping[str, Provider], models: Mapping[str, Mapping[str, str]]) -> dict[str, list[ModelSpec]]:
    chains: dict[str, list[ModelSpec]] = {}
    for tier, order in PROVIDER_ORDER.items():
        chains[tier] = [ModelSpec(p, models[p][tier]) for p in order if p in providers and p in models]
    strong = chains["strong"]
    primary = strong[0].provider if strong else None
    # Critic prefers a different provider than the strong tier's primary.
    chains["critic"] = sorted(strong, key=lambda s: s.provider == primary)
    return chains
