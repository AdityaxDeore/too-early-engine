"""Scout: is each blocker cleared today? Dated metric evidence only, no opinions.

Deterministic by design (no model call): a status needs a dated number from
the metric registry plus a registry threshold or history, otherwise "unknown".
"""

from __future__ import annotations

from ..corpus import SeedAttempt, SeedMetric
from ..ledger import LedgerEntry
from ..models import Evidence, WakeCondition
from ..orchestrator import StepOutcome
from ..text import tokenize
from .base import RunContext

NEAR_RATIO = 1.5  # within 50% of threshold => "almost"
CLEARED_GAIN, ALMOST_GAIN = 10.0, 3.0  # history rule: improvement since attempt year
_WAKE = {"cleared": "met", "almost": "near", "still_blocked": "unmet", "unknown": "unknown"}
_RANK = {"still_blocked": 0, "unknown": 1, "almost": 2, "cleared": 3}


def _num(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        return None


def _fmt(value: float) -> str:
    return str(int(value)) if value == int(value) else f"{value:.4g}"


def _phrase_in(phrase: str, tags: list[set[str]]) -> bool:
    tokens = set(tokenize(phrase))
    return bool(tokens) and any(tokens <= tag for tag in tags)


def match_metric(kind: str, detail: str, attempt: SeedAttempt | None, metrics: tuple[SeedMetric, ...]) -> SeedMetric | None:
    """Pick the registry metric that speaks to this blocker, or None.

    A metric must (1) list the blocker kind, (2) share a domain phrase with the
    attempt's idea tags, and (3) if it declares detail_terms, be named by the
    blocker text. Kind alone is never enough: a cost metric for LLM tokens says
    nothing about the price of a headset.
    """
    if attempt is None:
        return None
    tags = [set(tokenize(t)) for t in attempt.idea_tags]
    words = set(tokenize(detail))
    best, best_score = None, 0
    for metric in metrics:
        if kind not in metric.kinds:
            continue
        domain = sum(1 for k in metric.keywords if _phrase_in(k, tags))
        if not domain:
            continue
        terms = sum(1 for t in metric.detail_terms if set(tokenize(t)) & words)
        if metric.detail_terms and not terms:
            continue
        score = 2 * domain + terms
        if score > best_score:
            best, best_score = metric, score
    return best


def baseline(metric: SeedMetric, attempt_year: int | None) -> tuple[str, float] | None:
    """Latest sourced history point on or before the attempt year (never extrapolated)."""
    if not attempt_year:
        return None
    past = sorted((d, v) for d, v in metric.history if d[:4].isdigit() and int(d[:4]) <= attempt_year)
    return past[-1] if past and past[-1][1] else None


def assess(metric: SeedMetric, attempt_year: int | None) -> tuple[str, str]:
    """Return (status, rule) for a metric relative to an attempt."""
    value = _num(metric.value)
    if value is None:
        return "unknown", "metric value is not numeric"
    if metric.threshold is not None:
        t = metric.threshold
        met = value >= t if metric.higher_is_better else value <= t
        if met:
            return "cleared", f"{_fmt(value)} meets registry threshold {_fmt(t)}"
        gap = (t / value if value else float("inf")) if metric.higher_is_better else value / t if t else float("inf")
        status = "almost" if gap <= NEAR_RATIO else "still_blocked"
        return status, f"{_fmt(value)} vs registry threshold {_fmt(t)}"
    base = baseline(metric, attempt_year)
    if base is not None:
        gain = value / base[1] if metric.higher_is_better else base[1] / value if value else 0.0
        status = "cleared" if gain >= CLEARED_GAIN else "almost" if gain >= ALMOST_GAIN else "still_blocked"
        return status, f"{gain:.1f}x change since {base[0]}"
    return "unknown", "registry has no threshold or history for this metric"


def wake_threshold(metric: SeedMetric, attempt_year: int | None) -> str:
    """The value that would clear the blocker: registry threshold, else 10x the attempt-era level."""
    unit = f" {metric.unit}" if metric.unit else ""
    if metric.threshold is not None:
        return f"{'>=' if metric.higher_is_better else '<='} {_fmt(metric.threshold)}{unit}"
    base = baseline(metric, attempt_year)
    if base is None:
        return "not set in registry"
    goal = base[1] * CLEARED_GAIN if metric.higher_is_better else base[1] / CLEARED_GAIN
    direction = "above" if metric.higher_is_better else "below"
    return f"{'>=' if metric.higher_is_better else '<='} {_fmt(goal)}{unit} ({_fmt(CLEARED_GAIN)}x {direction} {_fmt(base[1])} in {base[0][:4]})"


def evaluate(entry: LedgerEntry, attempt: SeedAttempt | None, ctx: RunContext) -> bool:
    """Fill status/evidence on a ledger entry. Returns True if reused from cache."""
    metric = match_metric(entry.kind, entry.detail, attempt, ctx.corpus.metrics)
    if metric is None:
        entry.rule = "no dated metric in registry for this blocker"
        return False
    cached = ctx.evidence_cache.get(ctx.corpus.fingerprint, metric.metric, entry.attempt_year)
    evidence: Evidence | None
    if cached is None:
        status, rule = assess(metric, entry.attempt_year)
        evidence = Evidence(
            metric=metric.metric,
            value=f"{metric.value} {metric.unit}".strip(),
            as_of=metric.as_of,
            source_url=metric.source_url,
        )
        ctx.evidence_cache.put(ctx.corpus.fingerprint, metric.metric, entry.attempt_year, (status, evidence, rule))
        reused = False
    else:
        status, evidence, rule = cached
        reused = True
    entry.status, entry.evidence, entry.metric, entry.rule = status, evidence, metric.metric, rule
    return reused


def wake_conditions(ctx: RunContext) -> list[WakeCondition]:
    worst: dict[str, LedgerEntry] = {}
    for e in ctx.ledger.entries:
        if e.metric and e.evidence and (e.metric not in worst or _RANK[e.status] < _RANK[worst[e.metric].status]):
            worst[e.metric] = e
    out = []
    for name, entry in worst.items():
        metric = next(m for m in ctx.corpus.metrics if m.metric == name)
        threshold = wake_threshold(metric, entry.attempt_year)
        out.append(
            WakeCondition(
                metric=name,
                threshold=threshold,
                current=f"{metric.value} {metric.unit} (as of {metric.as_of})".replace("  ", " "),
                status=_WAKE[entry.status],  # type: ignore[arg-type]
                source_url=metric.source_url,
            )
        )
    return out


async def scout(ctx: RunContext) -> StepOutcome:
    if not ctx.ledger.entries:
        return StepOutcome("no blockers to check", "skipped")
    seeds = {s.id: s for s in ctx.selected}
    reused = sum(evaluate(e, seeds.get(e.attempt_id), ctx) for e in ctx.ledger.entries)
    ctx.wake_conditions = wake_conditions(ctx)
    with_evidence = sum(1 for e in ctx.ledger.entries if e.evidence)
    return StepOutcome(
        f"deterministic: {with_evidence}/{len(ctx.ledger.entries)} blockers have dated evidence; "
        f"{reused} reused from ledger cache; {len(ctx.wake_conditions)} wake conditions"
    )
