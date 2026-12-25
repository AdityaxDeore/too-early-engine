from __future__ import annotations

import pytest
from conftest import FakeProvider, as_json, fake_router
from pydantic import BaseModel
from too_early_engine.config import DEFAULT_MODELS, Settings
from too_early_engine.meter import BudgetExceeded, RunMeter
from too_early_engine.pricing import PriceTable
from too_early_engine.providers import ProviderError
from too_early_engine.router import (
    LLMRequest,
    ModelRouter,
    ModelSpec,
    ProviderDown,
    build_chains,
    extract_json,
)


class Answer(BaseModel):
    text: str


def req(prompt: str = "what is it?", **kw: object) -> LLMRequest:
    return LLMRequest(
        task="t", tier=kw.pop("tier", "small"), system="t", prompt=prompt, schema=Answer,  # type: ignore[arg-type]
        extractive=lambda: Answer(text="extractive"), **kw,  # type: ignore[arg-type]
    )


async def test_demo_router_is_extractive_and_free() -> None:
    router = ModelRouter.from_settings(Settings(force_demo=True))
    meter = RunMeter(1.0)
    result = await router.complete_json(req(), meter)
    assert router.demo and result.source == "demo" and result.value == Answer(text="extractive")
    panel = meter.cost_panel(0)
    assert panel.total_cost_usd == 0.0 and panel.models[0].name == "demo-extractive"


async def test_fallback_chain_moves_to_next_provider_on_failure() -> None:
    down = FakeProvider("a", default=ProviderError("a", "HTTP 503", 503))
    up = FakeProvider("b", default=as_json({"text": "from b"}))
    meter = RunMeter(1.0)
    result = await fake_router(down, up).complete_json(req(), meter)
    assert result.value == Answer(text="from b") and result.source == "model"
    assert [r.ok for r in meter.records] == [False, True]


async def test_all_providers_down_raises_provider_down() -> None:
    router = fake_router(FakeProvider("a", default=ProviderError("a", "x")), FakeProvider("b", default=ProviderError("b", "x")))
    with pytest.raises(ProviderDown):
        await router.complete_json(req(), RunMeter(1.0))


async def test_hard_budget_blocks_call_before_spending() -> None:
    provider = FakeProvider("a", default=as_json({"text": "x"}))
    router = fake_router(provider, model="unpriced-model")  # unpriced => conservative ceiling price
    meter = RunMeter(0.000001)
    with pytest.raises(BudgetExceeded):
        await router.complete_json(req(max_tokens=600), meter)
    assert provider.calls == [] and meter.spent_usd == 0.0


async def test_cost_accounting_uses_price_table() -> None:
    provider = FakeProvider("anthropic", default=as_json({"text": "x" * 40}))
    router = fake_router(provider, model="claude-haiku-5-5")
    meter = RunMeter(1.0)
    await router.complete_json(req("p" * 400), meter)
    rec = meter.records[0]
    assert rec.cost_usd == pytest.approx(PriceTable().cost("anthropic", "claude-haiku-5-5", rec.tokens_in, rec.tokens_out))
    assert rec.cost_usd > 0 and rec.price_known


async def test_exact_then_semantic_cache_hits_skip_the_provider() -> None:
    provider = FakeProvider("a", default=as_json({"text": "cached"}))
    router = fake_router(provider)
    meter = RunMeter(1.0)
    first = await router.complete_json(req("battery cost for electric cars"), meter)
    second = await router.complete_json(req("battery cost for electric cars"), meter)
    third = await router.complete_json(req("Battery cost, for electric cars?"), meter)
    assert (first.source, second.source, third.source) == ("model", "cache", "semantic_cache")
    assert len(provider.calls) == 1
    assert meter.cost_panel(0).cache_hits == 2


async def test_invalid_json_gets_exactly_one_repair_retry() -> None:
    provider = FakeProvider("a", replies={"t": ["not json", as_json({"text": "fixed"})]})
    result = await fake_router(provider).complete_json(req(), RunMeter(1.0))
    assert result.value == Answer(text="fixed")
    assert len(provider.calls) == 2 and "failed validation" in provider.calls[1]["prompt"]


async def test_repair_is_capped_then_falls_back_to_next_provider() -> None:
    bad = FakeProvider("a", default='{"wrong": 1}')
    good = FakeProvider("b", default=as_json({"text": "ok"}))
    result = await fake_router(bad, good).complete_json(req(), RunMeter(1.0))
    assert len(bad.calls) == 2 and result.value == Answer(text="ok")


def test_critic_prefers_a_different_provider_than_strong() -> None:
    providers = {"anthropic": object(), "openai": object()}
    chains = build_chains(providers, DEFAULT_MODELS)  # type: ignore[arg-type]
    assert chains["strong"][0].provider == "anthropic"
    assert chains["critic"][0].provider == "openai"
    single = build_chains({"gemini": object()}, DEFAULT_MODELS)  # type: ignore[arg-type]
    assert single["critic"] == single["strong"]  # only one provider: same one is acceptable


def test_difficulty_routing_escalates_hard_or_long_requests() -> None:
    router = ModelRouter({"a": FakeProvider("a")}, {"small": [ModelSpec("a", "s")], "strong": [ModelSpec("a", "l")]})
    assert router.route_tier(req()) == "small"
    assert router.route_tier(req(hard=True)) == "strong"
    assert router.route_tier(req("word " * 4000)) == "strong"
    assert [t for t, _ in router.chain_for("small")] == ["small", "strong"]


def test_extract_json_handles_fences_and_prose() -> None:
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! {"a": {"b": 2}} done') == {"a": {"b": 2}}
    with pytest.raises(ValueError):
        extract_json("no object here")


def test_settings_without_keys_is_demo_and_keys_enable_live() -> None:
    assert Settings.from_env({}).demo
    live = Settings.from_env({"ANTHROPIC_API_KEY": "sk-test", "OPENAI_API_KEY": "sk-test"})
    assert not live.demo
    router = ModelRouter.from_settings(live)
    assert set(router.providers) == {"anthropic", "openai"} and not router.demo
    assert ModelRouter.from_settings(Settings.from_env({"ANTHROPIC_API_KEY": "k", "DEMO_MODE": "1"})).demo
