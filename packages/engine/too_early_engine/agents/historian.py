"""Retrieval + Historian: earlier attempts, each with a source link."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..citations import adds_no_new_facts, keep_sourced
from ..models import Attempt
from ..orchestrator import StepOutcome
from ..rag import collapse_by_group, shrink_context
from ..safety import mask_pii
from .base import TOKEN_BUDGETS, RunContext, ask

MAX_ATTEMPTS = 8


class Pick(BaseModel):
    attempt_id: str
    summary: str = Field(default="", max_length=400)


class HistorianOut(BaseModel):
    picks: list[Pick] = Field(default_factory=list, max_length=12)


async def retrieve(ctx: RunContext) -> StepOutcome:
    if not ctx.subject:
        return StepOutcome("no idea given and no matched idea; retrieval skipped", "skipped")
    hits = collapse_by_group(ctx.retriever.search(ctx.subject, k=24))
    if ctx.subject != ctx.idea:  # subject is a matched idea tag: keep attempts that carry that exact tag
        hits = [h for h in hits if ctx.subject in h.doc.meta.get("tags", "").split(", ")]
    ctx.hits = hits[:MAX_ATTEMPTS]
    budget = TOKEN_BUDGETS["historian"]
    ctx.passages = shrink_context(ctx.subject, ctx.hits, budget)
    used = sum(p.tokens for p in ctx.passages)
    via = "" if ctx.subject == ctx.idea else f" for matched idea '{ctx.subject}'"
    return StepOutcome(
        f"hybrid BM25+vector RRF{via}: {len(ctx.hits)} attempts matched; context {used}/{budget} tokens"
    )


async def historian(ctx: RunContext) -> StepOutcome:
    candidates = {}
    for hit in ctx.hits:
        seed = ctx.corpus.attempt(hit.doc.meta.get("attempt_id", ""))
        if seed:
            candidates[seed.id] = seed
    if not candidates:
        return StepOutcome("no sourced earlier attempts found in corpus")

    def extractive() -> HistorianOut:
        return HistorianOut(picks=[Pick(attempt_id=a.id, summary=a.summary[:400]) for a in candidates.values()])

    out, via = await ask(
        ctx,
        task="historian",
        tier="small",
        schema=HistorianOut,
        instructions="Select attempts from the data that genuinely tried this idea; give each a one-sentence summary.",
        blocks=[(f"attempt_id={p.group}", p.text) for p in ctx.passages],
        extractive=extractive,
    )
    picked, unknown, seen = [], 0, set()
    for pick in out.picks:
        seed = candidates.get(pick.attempt_id)
        if seed is None:
            unknown += 1  # not in retrieved set: hallucinated id
            continue
        if seed.id in seen:
            continue
        seen.add(seed.id)
        summary = pick.summary.strip()
        if not summary or not adds_no_new_facts(summary, seed.search_text()):
            summary = seed.summary
        picked.append(
            (
                seed,
                Attempt(
                    name=seed.name,
                    year=seed.year,
                    type=seed.type,  # type: ignore[arg-type]
                    outcome=seed.outcome,  # type: ignore[arg-type]
                    summary=mask_pii(summary),
                    source_url=seed.source_url,
                    source_title=seed.source_title,
                ),
            )
        )
    kept, unsourced = keep_sourced(picked, lambda p: p[1].source_url)
    kept.sort(key=lambda p: (p[1].year is None, p[1].year or 0))
    ctx.selected = [s for s, _ in kept]
    ctx.attempts = [a for _, a in kept]
    dropped = unknown + unsourced
    return StepOutcome(f"{len(ctx.attempts)} sourced attempts via {via}; {dropped} unsourced/unknown dropped")
