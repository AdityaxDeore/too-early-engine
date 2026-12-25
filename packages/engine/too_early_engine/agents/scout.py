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
    return str(int(value)) if value == int(value) else f"{value:g}"


def match_metric(kind: str, detail: str, attempt: SeedAttempt | None, metrics: tuple[SeedMetric, ...]) -> SeedMetric | None:
    """Pick the registry metric that best fits a blocker (kind + keyword overlap)."""
    context = set(tokenize(f"{detail} {' '.join(attempt.idea_tags) if attempt else ''}"))
    best, best_score = None, 0
    for metric in metrics:
        if metric.kinds and kind not in metric.kinds:
            continue
        overlap = len(context & set(tokenize(f"{metric.metric} {' '.join(metric.keywords)}")))
        if metric.keywords and not context & set(tokenize(" ".join(metric.keywords))):
            continue
        if not metric.kinds and overlap < 2:
            continue
        score = overlap + (2 if metric.kinds else 0)
        if score > best_score:
            best, best_score = metric, score
    return best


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
    if metric.history and attempt_year:
        past = sorted((d, v) for d, v in metric.history if d[:4].isdigit() and int(d[:4]) <= attempt_year)
        if past and past[-1][1]:
            base = past[-1][1]
            gain = value / base if metric.higher_is_better else base / value if value else 0.0
            status = "cleared" if gain >= CLEARED_GAIN else "almost" if gain >= ALMOST_GAIN else "still_blocked"
            return status, f"{gain:.1f}x change since {past[-1][0]}"
    return "unknown", "registry has no threshold or history for this metric"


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
        threshold = f"{_fmt(metric.threshold)} {metric.unit}".strip() if metric.threshold is not None else "not set in registry"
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
