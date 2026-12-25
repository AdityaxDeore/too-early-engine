"""Run context shared by agents, and the grounded `ask` helper."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TypeVar

from pydantic import BaseModel

from ..corpus import Corpus, SeedAttempt
from ..ledger import BlockerLedger, EvidenceCache
from ..meter import BudgetExceeded, RunMeter
from ..models import AnalyzeRequest, Attempt, Competitor, FirstExperiment, Tier, WakeCondition
from ..rag import Hit, HybridRetriever, Passage
from ..router import LLMRequest, ModelRouter, ProviderDown
from ..safety import DATA_POLICY, wrap_untrusted
from ..text import estimate_tokens

M = TypeVar("M", bound=BaseModel)

# Per-agent prompt token budgets (context engineering: each agent sees only what it needs).
TOKEN_BUDGETS: dict[str, int] = {
    "historian": 1800,
    "coroner": 2000,
    "critic": 1000,
    "judge": 1000,
    "innovator": 1000,
    "experiment_coach": 600,
}


@dataclass
class RunContext:
    request: AnalyzeRequest
    idea: str
    subject: str  # what is analysed: the idea, or in no-idea founder runs the top matched idea
    corpus: Corpus
    retriever: HybridRetriever
    router: ModelRouter
    meter: RunMeter
    evidence_cache: EvidenceCache
    hits: list[Hit] = field(default_factory=list)
    passages: list[Passage] = field(default_factory=list)
    selected: list[SeedAttempt] = field(default_factory=list)
    attempts: list[Attempt] = field(default_factory=list)
    ledger: BlockerLedger = field(default_factory=BlockerLedger)
    wake_conditions: list[WakeCondition] = field(default_factory=list)
    competitors: list[Competitor] = field(default_factory=list)
    matched_ideas: list[str] = field(default_factory=list)
    matched_seeds: list[SeedAttempt] = field(default_factory=list)
    improvements: list[str] = field(default_factory=list)
    twist: str | None = None
    first_experiment: FirstExperiment | None = None
    prelim: tuple[str, float] = ("insufficient_evidence", 0.0)
    counterargument: str | None = None
    summary: str | None = None
    partial: bool = False

    def seed_by_name(self, name: str) -> SeedAttempt | None:
        return next((a for a in self.selected if a.name == name), None)


def from_model(via: str) -> bool:
    """True when the value came from an LLM (live or cached) and must be grounded."""
    return via.startswith("model:") or via in {"cache", "semantic_cache"}


def _system(task: str, instructions: str) -> str:
    return (
        f"You are the {task} agent of Too Early Engine. {instructions}\n{DATA_POLICY}\n"
        "Use only facts present in the data. Never invent names, years, numbers, quotes or URLs."
    )


def build_prompt(idea: str, blocks: Sequence[tuple[str, str]], token_budget: int) -> str:
    """Idea + delimited data blocks, adding whole blocks only while they fit the budget."""
    parts = [f"Idea under analysis: {idea or '(none given)'}"]
    used = estimate_tokens(parts[0])
    for source_id, text in blocks:
        block = wrap_untrusted(text, source_id)
        cost = estimate_tokens(block)
        if used + cost > token_budget:
            break
        parts.append(block)
        used += cost
    return "\n\n".join(parts)


async def ask(
    ctx: RunContext,
    *,
    task: str,
    tier: Tier,
    schema: type[M],
    instructions: str,
    blocks: Sequence[tuple[str, str]],
    extractive: Callable[[], M],
    max_tokens: int = 600,
    hard: bool = False,
) -> tuple[M, str]:
    """Route a structured request; on budget/provider failure fall back to the extractor.

    Returns (value, via) where via is 'demo', 'cache', 'model:<id>' or 'fallback:<reason>'.
    Callers must still ground the value against sources.
    """
    request = LLMRequest(
        task=task,
        tier=tier,
        system=_system(task, instructions),
        prompt=build_prompt(ctx.subject, blocks, TOKEN_BUDGETS.get(task, 1000)),
        schema=schema,
        extractive=extractive,
        max_tokens=max_tokens,
        hard=hard,
    )
    try:
        result = await ctx.router.complete_json(request, ctx.meter)
    except BudgetExceeded:
        ctx.partial = True
        return extractive(), "fallback:budget"
    except ProviderDown:
        ctx.partial = True
        return extractive(), "fallback:provider_down"
    via = result.source if result.source in {"demo", "cache", "semantic_cache"} else f"model:{result.model}"
    return result.value, via  # type: ignore[return-value]
