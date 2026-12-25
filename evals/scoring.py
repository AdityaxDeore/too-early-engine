"""Score AnalysisResult dicts against eval cases and aggregate measured numbers."""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from data.ingest.schema import VERDICT_LABELS, is_https_url
from evals.cases import EvalCase

EARLY = frozenset({"too_early", "almost"})
READY = frozenset({"now", "already_exists"})
ABSTAIN = "insufficient_evidence"


@dataclass(frozen=True)
class CaseScore:
    case_id: str
    expected: str
    predicted: str | None
    correct: bool
    directional: bool
    abstained: bool
    schema_errors: tuple[str, ...]
    contaminated: bool
    cost_usd: float
    tokens: int
    cache_hits: int
    latency_ms: float  # wall clock measured by the runner, not self-reported


def schema_errors(result: Any) -> list[str]:
    """Contract checks that matter for honesty: label validity and sourcing."""
    if not isinstance(result, dict):
        return ["result is not an object"]
    errors: list[str] = []
    verdict = result.get("verdict")
    if not isinstance(verdict, dict) or verdict.get("label") not in VERDICT_LABELS:
        errors.append("verdict.label missing or invalid")
    for attempt in result.get("attempts") or []:
        if not is_https_url(attempt.get("source_url")):
            errors.append(f"unsourced attempt {attempt.get('name')!r}")
    for blocker in result.get("blockers") or []:
        quote = blocker.get("quote")
        if quote is not None and not isinstance(quote, str):
            errors.append("blocker quote must be null or string")
        evidence = blocker.get("evidence")
        if evidence and not is_https_url(evidence.get("source_url")):
            errors.append("blocker evidence without source_url")
    if not isinstance(result.get("cost_panel"), dict):
        errors.append("cost_panel missing")
    return errors


def _usage(result: dict[str, Any]) -> tuple[float, int, int]:
    panel = result.get("cost_panel") or {}
    tokens = sum(
        int(m.get("tokens_in", 0)) + int(m.get("tokens_out", 0)) for m in panel.get("models") or []
    )
    return float(panel.get("total_cost_usd", 0.0)), tokens, int(panel.get("cache_hits", 0))


def score_case(case: EvalCase, result: Any, latency_ms: float) -> CaseScore:
    errors = schema_errors(result)
    label = None
    if isinstance(result, dict) and isinstance(result.get("verdict"), dict):
        label = result["verdict"].get("label")
    cost, tokens, hits = _usage(result) if isinstance(result, dict) else (0.0, 0, 0)
    expected_early = case.expected_label in EARLY
    return CaseScore(
        case_id=case.id,
        expected=case.expected_label,
        predicted=label,
        correct=label == case.expected_label,
        directional=(label in EARLY and expected_early) or (label in READY and not expected_early),
        abstained=label == ABSTAIN,
        schema_errors=tuple(errors),
        contaminated=case.recognition_contamination,
        cost_usd=cost,
        tokens=tokens,
        cache_hits=hits,
        latency_ms=latency_ms,
    )


def _rate(flags: list[bool]) -> float | None:
    return round(sum(flags) / len(flags), 4) if flags else None


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * (len(ordered) - 1))))
    return round(ordered[index], 3)


def aggregate(scores: Iterable[CaseScore]) -> dict[str, Any]:
    rows = list(scores)
    if not rows:
        raise ValueError("no scores to aggregate")
    clean = [s for s in rows if not s.contaminated]
    latencies = [s.latency_ms for s in rows]
    total_cost = sum(s.cost_usd for s in rows)
    total_tokens = sum(s.tokens for s in rows)
    return {
        "n": len(rows),
        "accuracy": _rate([s.correct for s in rows]),
        "directional_accuracy": _rate([s.directional for s in rows]),
        "abstain_rate": _rate([s.abstained for s in rows]),
        "schema_valid_rate": _rate([not s.schema_errors for s in rows]),
        "n_low_contamination": len(clean),
        "accuracy_low_contamination": _rate([s.correct for s in clean]),
        "total_cost_usd": round(total_cost, 6),
        "mean_cost_usd": round(total_cost / len(rows), 6),
        "total_tokens": total_tokens,
        "mean_tokens": round(total_tokens / len(rows), 1),
        "cache_hits": sum(s.cache_hits for s in rows),
        "latency_ms_p50": round(statistics.median(latencies), 3),
        "latency_ms_p95": _percentile(latencies, 95),
    }


def score_to_dict(score: CaseScore) -> dict[str, Any]:
    data = asdict(score)
    data["schema_errors"] = list(score.schema_errors)
    return data
