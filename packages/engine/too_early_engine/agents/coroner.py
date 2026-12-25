"""Coroner: why each attempt failed. Quote verbatim or null; unsupported blockers dropped."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..citations import adds_no_new_facts, normalize_for_match, verify_quote
from ..corpus import SeedAttempt
from ..ledger import LedgerEntry
from ..models import BLOCKER_KINDS
from ..orchestrator import StepOutcome
from .base import RunContext, ask


class FoundBlocker(BaseModel):
    attempt_id: str
    kind: str
    detail: str = Field(max_length=300)
    quote: str | None = None


class CoronerOut(BaseModel):
    blockers: list[FoundBlocker] = Field(default_factory=list, max_length=40)


def _block_text(seed: SeedAttempt) -> str:
    lines = [f"{seed.name} ({seed.year or 'year unknown'}), outcome: {seed.outcome}."]
    lines += [f"Known blocker [{b.kind}]: {b.detail}" + (f' Quote: "{b.quote}"' if b.quote else "") for b in seed.blockers]
    if seed.source_text:
        lines.append(f"Source text: {seed.source_text}")
    return "\n".join(lines)


def ground_blocker(found: FoundBlocker, seed: SeedAttempt) -> FoundBlocker | None:
    """Keep a blocker only if the sources support it; quotes must be verbatim."""
    kind = found.kind if found.kind in BLOCKER_KINDS else "other"
    seed_same_kind = [b for b in seed.blockers if b.kind == kind]
    if not seed.source_text and not seed_same_kind:
        return None  # no source text to support a new blocker kind
    detail = found.detail.strip()
    if not detail or not adds_no_new_facts(detail, seed.search_text()):
        if not seed_same_kind:
            return None
        detail = seed_same_kind[0].detail
    allowed = [seed.source_text, *(b.quote for b in seed.blockers if b.quote)]
    return FoundBlocker(attempt_id=seed.id, kind=kind, detail=detail, quote=verify_quote(found.quote, allowed))


async def coroner(ctx: RunContext) -> StepOutcome:
    seeds = {s.id: s for s in ctx.selected}
    if not seeds:
        return StepOutcome("no attempts to examine", "skipped")

    def extractive() -> CoronerOut:
        return CoronerOut(
            blockers=[
                FoundBlocker(attempt_id=s.id, kind=b.kind, detail=b.detail, quote=b.quote)
                for s in seeds.values()
                for b in s.blockers
            ][:40]
        )

    out, via = await ask(
        ctx,
        task="coroner",
        tier="small",
        schema=CoronerOut,
        instructions=(
            "For each attempt, list why it failed. kind is one of "
            f"{', '.join(BLOCKER_KINDS)}. quote must be copied verbatim from the data or null."
        ),
        blocks=[(f"attempt_id={s.id}", _block_text(s)) for s in seeds.values()],
        extractive=extractive,
        max_tokens=900,
    )
    seen: set[tuple[str, str, str]] = set()
    dropped = quotes = 0
    for found in out.blockers:
        seed = seeds.get(found.attempt_id)
        grounded = ground_blocker(found, seed) if seed else None
        if grounded is None or seed is None:
            dropped += 1
            continue
        key = (seed.id, grounded.kind, normalize_for_match(grounded.detail))
        if key in seen:
            continue
        seen.add(key)
        quotes += grounded.quote is not None
        ctx.ledger.add(
            LedgerEntry(
                attempt_id=seed.id,
                attempt_name=seed.name,
                attempt_year=seed.year,
                kind=grounded.kind,
                detail=grounded.detail,
                quote=grounded.quote,
            )
        )
    n = len(ctx.ledger.entries)
    return StepOutcome(f"{n} blockers via {via}; {quotes} verbatim quotes; {dropped} unsupported dropped")
