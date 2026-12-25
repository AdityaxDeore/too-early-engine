"""Critic (only on disagreement/low confidence) and Judge (adds no new facts)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..citations import adds_no_new_facts
from ..orchestrator import StepOutcome
from .base import RunContext, ask, from_model

CRITIC_CONFIDENCE = 0.6


def rule_verdict(ctx: RunContext) -> tuple[str, float]:
    """Deterministic label + confidence from the ledger. The Judge cannot override it."""
    if not ctx.attempts:
        return "insufficient_evidence", 0.1
    if any(a.outcome == "succeeded" for a in ctx.attempts):
        return "already_exists", 0.7
    entries = ctx.ledger.entries
    counts = ctx.ledger.counts()
    known = counts["cleared"] + counts["almost"] + counts["still_blocked"]
    if not entries or not known:
        return "insufficient_evidence", 0.25
    label = "too_early" if counts["still_blocked"] else "almost" if counts["almost"] else "now"
    with_evidence = sum(1 for e in entries if e.evidence)
    confidence = 0.3 + 0.4 * known / len(entries) + 0.2 * with_evidence / len(entries)
    if ctx.ledger.disagreement():
        confidence -= 0.15
    cap = 0.5 + 0.1 * min(4, len(entries))  # few blockers => little evidence => lower ceiling
    return label, round(min(cap, max(0.05, confidence)), 2)


def needs_critic(ctx: RunContext) -> bool:
    ctx.prelim = rule_verdict(ctx)
    return bool(ctx.attempts) and (ctx.prelim[1] < CRITIC_CONFIDENCE or ctx.ledger.disagreement())


def facts(ctx: RunContext) -> str:
    lines = [f"{a.name} ({a.year}) {a.type} {a.outcome}: {a.summary}" for a in ctx.attempts]
    lines.append(ctx.ledger.facts())
    lines.append(f"label={ctx.prelim[0]} confidence={ctx.prelim[1]}")
    return "\n".join(lines)


def extractive_counterargument(ctx: RunContext) -> str:
    entries = ctx.ledger.entries
    blocked = [e for e in entries if e.status == "still_blocked" and e.evidence]
    if blocked:
        e = blocked[0]
        return (
            f"{e.attempt_name} was stopped by {e.kind}: {e.detail.rstrip('.')}. "
            f"The latest registry figure ({e.evidence.metric}: {e.evidence.value}, {e.evidence.as_of}) "  # type: ignore[union-attr]
            "still marks this blocker as unresolved."
        )
    unknown = [e for e in entries if e.status == "unknown"]
    if unknown:
        kinds = sorted({e.kind for e in unknown})
        return (
            f"{len(unknown)} of {len(entries)} recorded blockers ({', '.join(kinds)}) have no dated evidence "
            "that they have cleared, so the same causes could stop this idea again."
        )
    almost = [e for e in entries if e.status == "almost" and e.evidence]
    if almost:
        e = almost[0]
        return (
            f"The {e.kind} blocker that stopped {e.attempt_name} is only almost cleared: "
            f"{e.evidence.metric} at {e.evidence.value} ({e.evidence.as_of}) has not reached the registry threshold."  # type: ignore[union-attr]
        )
    if any(a.outcome == "succeeded" for a in ctx.attempts):
        return "A sourced attempt already succeeded, so a new entrant must beat an incumbent rather than a blocker."
    if entries:
        return "Every recorded blocker reads as cleared, but demand and distribution are not measured by this engine."
    return "No sourced earlier attempts were found, so there is no evidence either way."


def extractive_summary(ctx: RunContext) -> str:
    lead = ""
    if not ctx.idea:
        if not ctx.subject or not ctx.matched_seeds:
            return "No idea given and nothing in the corpus matched the profile, so there is no verdict."
        seed = ctx.matched_seeds[0]
        year = f" ({seed.year})" if seed.year else ""
        lead = f"No idea given; analysed the closest match to your profile, '{ctx.subject}' (from {seed.name}{year}). "
    if not ctx.attempts:
        return lead + "No sourced earlier attempts matched this idea in the corpus."
    names = ", ".join(f"{a.name} ({a.year})" if a.year else a.name for a in ctx.attempts[:4])
    if len(ctx.attempts) > 4:
        names += f" and {len(ctx.attempts) - 4} more"
    c = ctx.ledger.counts()
    return lead + (
        f"Found {len(ctx.attempts)} earlier attempt{'' if len(ctx.attempts) == 1 else 's'}: {names}. Of {len(ctx.ledger.entries)} recorded blockers, "
        f"{c['cleared']} cleared, {c['almost']} almost, {c['still_blocked']} still blocked, {c['unknown']} unknown."
    )


class CriticOut(BaseModel):
    counterargument: str = Field(max_length=600)


class JudgeOut(BaseModel):
    summary: str = Field(max_length=700)


async def critic(ctx: RunContext) -> StepOutcome:
    fallback = extractive_counterargument(ctx)
    out, via = await ask(
        ctx,
        task="critic",
        tier="critic",
        schema=CriticOut,
        instructions="Argue the strongest case that this idea will still fail, using only the ledger facts.",
        blocks=[("ledger", facts(ctx))],
        extractive=lambda: CriticOut(counterargument=fallback),
    )
    text = out.counterargument.strip()
    grounded = bool(text) and (not from_model(via) or adds_no_new_facts(text, facts(ctx)))
    ctx.counterargument = text if grounded else fallback
    reason = "disagreement" if ctx.ledger.disagreement() else f"confidence {ctx.prelim[1]}"
    return StepOutcome(f"triggered by {reason}; via {via}{'' if grounded else '; ungrounded output replaced'}")


async def judge(ctx: RunContext) -> StepOutcome:
    ctx.prelim = rule_verdict(ctx)
    fallback = extractive_summary(ctx)
    out, via = await ask(
        ctx,
        task="judge",
        tier="small",
        schema=JudgeOut,
        instructions="Write a two-sentence verdict summary. Do not add any fact absent from the ledger.",
        blocks=[("ledger", facts(ctx))],
        extractive=lambda: JudgeOut(summary=fallback),
        hard=ctx.ledger.disagreement(),
    )
    text = out.summary.strip()
    grounded = bool(text) and (not from_model(via) or adds_no_new_facts(text, facts(ctx)))
    ctx.summary = text if grounded else fallback
    if ctx.counterargument is None:
        ctx.counterargument = extractive_counterargument(ctx)
    label, confidence = ctx.prelim
    return StepOutcome(f"{label} ({confidence}) via {via}{'' if grounded else '; new facts rejected'}")
