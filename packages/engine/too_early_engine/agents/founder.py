"""Founder Mode agents: Matchmaker, CompetitorAnalyst, Innovator, ExperimentCoach.

Every output is tied to a sourced attempt or a dated metric. Model output is
accepted only when it adds no facts beyond the ledger; otherwise the
deterministic extractive version is used.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..citations import adds_no_new_facts
from ..corpus import SeedAttempt
from ..ledger import LedgerEntry
from ..models import Competitor, FirstExperiment
from ..orchestrator import StepOutcome
from ..text import tokenize
from .base import RunContext, ask, from_model
from .scout import assess, match_metric

MAX_MATCHES = 5
MAX_IMPROVEMENTS = 3
_STATUS_OF = {"succeeded": "live", "failed": "dead", "discontinued": "dead", "unknown": "close"}
_GOOD = ("cleared", "almost")


def _year(seed: SeedAttempt) -> str:
    return f" ({seed.year})" if seed.year else ""


def _profile_terms(ctx: RunContext) -> set[str]:
    profile = ctx.request.founder_profile
    words = [ctx.idea]
    if profile:
        words += [*profile.skills, *profile.interests]
    return set(tokenize(" ".join(words)))


# ---- Matchmaker -----------------------------------------------------------


def _cleared_blocker(seed: SeedAttempt, ctx: RunContext) -> tuple[str, str, str] | None:
    """Best (kind, status, evidence line) among this attempt's blockers, if any is cleared/almost."""
    best: tuple[int, tuple[str, str, str]] | None = None
    for blocker in seed.blockers:
        metric = match_metric(blocker.kind, blocker.detail, seed, ctx.corpus.metrics)
        if metric is None:
            continue
        status, _ = assess(metric, seed.year)
        if status not in _GOOD:
            continue
        rank = 2 if status == "cleared" else 1
        line = f"{metric.metric}: {metric.value} {metric.unit}, as of {metric.as_of}; {metric.source_url}".replace("  ", " ")
        if best is None or rank > best[0]:
            best = (rank, (blocker.kind, status, line))
    return best[1] if best else None


async def matchmaker(ctx: RunContext) -> StepOutcome:
    """Old ideas that failed for a reason the metric registry now shows as cleared/almost."""
    terms = _profile_terms(ctx)
    scored: list[tuple[float, SeedAttempt, str]] = []
    for seed in ctx.corpus.attempts:
        if seed.outcome not in ("failed", "discontinued"):
            continue
        found = _cleared_blocker(seed, ctx)
        if found is None:
            continue
        kind, status, evidence = found
        overlap = len(terms & set(tokenize(f"{' '.join(seed.idea_tags)} {seed.summary}")))
        if terms and not overlap:
            continue  # unrelated to anything the founder wrote; an empty profile still sees every match
        score = overlap + (2.0 if status == "cleared" else 1.0)
        line = f"{seed.name}{_year(seed)}: {seed.summary} Blocker '{kind}' now {status} ({evidence})."
        scored.append((score, seed, line))
    scored.sort(key=lambda t: (-t[0], t[1].name))
    top = scored[:MAX_MATCHES]
    ctx.matched_seeds = [s for _, s, _ in top]
    if not ctx.idea and top and top[0][1].idea_tags:
        ctx.subject = top[0][1].idea_tags[0]
    ctx.matched_ideas = [line for _, _, line in top]
    return StepOutcome(
        f"deterministic: {len(top)} old ideas with a cleared/almost blocker matched to profile "
        f"(of {len(scored)} eligible)"
    )


# ---- Competitor Analyst ----------------------------------------------------


class Weakness(BaseModel):
    attempt_id: str
    weakness: str = Field(max_length=300)


class CompetitorOut(BaseModel):
    weaknesses: list[Weakness] = Field(default_factory=list, max_length=12)


def _seed_weakness(seed: SeedAttempt) -> str:
    if seed.blockers:
        b = seed.blockers[0]
        return f"{b.kind}: {b.detail}"
    return "No weakness recorded in the sourced data."


async def competitor_analyst(ctx: RunContext) -> StepOutcome:
    seeds = {s.id: s for s in ctx.selected}
    if not seeds:
        return StepOutcome("no sourced attempts to compare against", "skipped")

    def extractive() -> CompetitorOut:
        return CompetitorOut(weaknesses=[Weakness(attempt_id=s.id, weakness=_seed_weakness(s)) for s in seeds.values()])

    out, via = await ask(
        ctx,
        task="competitor_analyst",
        tier="small",
        schema=CompetitorOut,
        instructions="For each attempt_id, state its main weakness in one sentence using only the data.",
        blocks=[(f"attempt_id={s.id}", f"{s.name}: {s.summary} {_seed_weakness(s)}") for s in seeds.values()],
        extractive=extractive,
    )
    weakness = {s.id: _seed_weakness(s) for s in seeds.values()}
    replaced = 0
    for w in out.weaknesses:
        seed = seeds.get(w.attempt_id)
        if seed is None:
            continue
        text = w.weakness.strip()
        if text and (not from_model(via) or adds_no_new_facts(text, seed.search_text())):
            weakness[seed.id] = text
        else:
            replaced += 1
    ctx.competitors = [
        Competitor(name=s.name, status=_STATUS_OF.get(s.outcome, "close"), weakness=weakness[s.id], source_url=s.source_url)  # type: ignore[arg-type]
        for s in seeds.values()
    ]
    return StepOutcome(f"{len(ctx.competitors)} sourced competitors via {via}; {replaced} ungrounded weaknesses replaced")


# ---- Innovator -------------------------------------------------------------


class InnovatorOut(BaseModel):
    improvements: list[str] = Field(default_factory=list, max_length=MAX_IMPROVEMENTS)
    twist: str | None = Field(default=None, max_length=400)


def _improvement(e: LedgerEntry) -> str:
    evidence = f" ({e.evidence.metric}: {e.evidence.value}, as of {e.evidence.as_of})" if e.evidence else ""
    return f"Fix the {e.kind} problem that hit {e.attempt_name}: {e.detail.rstrip('.')}. Status today: {e.status}{evidence}."


def _twist_entry(ctx: RunContext) -> LedgerEntry | None:
    for status in ("cleared", "almost"):
        for e in ctx.ledger.entries:
            if e.status == status and e.evidence:
                return e
    return None


def _twist(e: LedgerEntry) -> str:
    assert e.evidence is not None
    return (
        f"Build on {e.evidence.metric} at {e.evidence.value} (as of {e.evidence.as_of}): the {e.kind} blocker "
        f"that stopped {e.attempt_name} is now {e.status}."
    )


def _improvement_entries(ctx: RunContext) -> list[LedgerEntry]:
    order = {"cleared": 0, "almost": 1, "unknown": 2, "still_blocked": 3}
    picked: list[LedgerEntry] = []
    kinds: set[str] = set()
    for e in sorted(ctx.ledger.entries, key=lambda x: order.get(x.status, 9)):
        if e.kind not in kinds:
            kinds.add(e.kind)
            picked.append(e)
    return picked[:MAX_IMPROVEMENTS]


async def innovator(ctx: RunContext) -> StepOutcome:
    entries = _improvement_entries(ctx)
    if not entries:
        return StepOutcome("no recorded weaknesses to improve on", "skipped")
    twist_entry = _twist_entry(ctx)
    fallback = InnovatorOut(
        improvements=[_improvement(e) for e in entries], twist=_twist(twist_entry) if twist_entry else None
    )
    facts = ctx.ledger.facts()
    out, via = await ask(
        ctx,
        task="innovator",
        tier="small",
        schema=InnovatorOut,
        instructions=(
            "Suggest up to three improvements, each tied to one ledger weakness, and one twist enabled by a "
            "cleared or almost-cleared blocker. If none is cleared, twist must be null."
        ),
        blocks=[("ledger", facts)],
        extractive=lambda: fallback,
    )
    model = from_model(via)
    improvements = [i.strip() for i in out.improvements if i.strip() and (not model or adds_no_new_facts(i, facts))]
    ctx.improvements = improvements or fallback.improvements
    twist = (out.twist or "").strip()
    if twist_entry is None:
        ctx.twist = None  # a twist must rest on a cleared blocker; none exists
    elif twist and (not model or adds_no_new_facts(twist, facts)):
        ctx.twist = twist
    else:
        ctx.twist = fallback.twist
    return StepOutcome(
        f"{len(ctx.improvements)} improvements via {via}; twist {'from ' + twist_entry.kind if twist_entry else 'withheld: no cleared blocker'}"
    )


# ---- Experiment Coach -------------------------------------------------------


def _extractive_experiment(ctx: RunContext, subject: str, entry: LedgerEntry | None) -> FirstExperiment:
    profile = ctx.request.founder_profile
    where = f" in {profile.location}" if profile and profile.location else ""
    angle = f", framed around the {entry.kind} problem that stopped {entry.attempt_name}" if entry else ""
    return FirstExperiment(
        test=f"Show a one-page offer for '{subject}'{angle}, and ask for a pre-order or waitlist signup.",
        audience=f"20 people{where} who match the target customer, reached directly (not friends or family).",
        kill_criterion="Stop or rethink if fewer than 2 of the 20 sign up or pre-order after seeing the offer.",
    )


async def experiment_coach(ctx: RunContext) -> StepOutcome:
    subject = ctx.subject
    if not subject:
        return StepOutcome("no idea or matched idea to test", "skipped")
    entries = _improvement_entries(ctx)
    fallback = _extractive_experiment(ctx, subject, entries[0] if entries else None)
    out, via = await ask(
        ctx,
        task="experiment_coach",
        tier="small",
        schema=FirstExperiment,
        instructions="Design one cheap first experiment: what to test, who to ask, and the result that means stop.",
        blocks=[("ledger", ctx.ledger.facts() or subject)],
        extractive=lambda: fallback,
        max_tokens=300,
    )
    complete = all(getattr(out, f).strip() for f in ("test", "audience", "kill_criterion"))
    ctx.first_experiment = out if complete else fallback
    return StepOutcome(f"first experiment via {via}")
