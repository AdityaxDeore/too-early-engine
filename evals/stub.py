"""Deterministic offline stand-in for the engine, used only to smoke the harness.

It retrieves seed attempts dated <= cutoff by keyword overlap and applies a
fixed rule. Token counts are its own deterministic estimate (chars / 4) and
prices come from data/seed/metrics.json (published per-token launch prices),
so cost numbers describe the stub's accounting, NOT a real model run.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any

from data.ingest.seed import load_attempts, load_metrics
from evals.ablation_config import AblationConfig
from evals.runner import AnalyzeFn

STOPWORDS = frozenset(
    "a an and the for of to with that you your from on in by or is it its are be as at "
    "can over no new like also into".split()
)
SHRUNK_TOP_K = 5
OUTPUT_TOKENS = 200
CHECK_CONFIDENCE = 0.6
AGENTS = ("historian", "coroner", "judge", "critic")


def _price_table() -> dict[str, tuple[float, float]]:
    """USD per 1M tokens (in, out) per tier, derived from sourced seed metrics."""
    by_id = {m["id"]: m["value"] for m in load_metrics()}
    return {
        "small": (by_id["small_llm_input_price"], by_id["small_llm_output_price"]),
        "strong": (by_id["frontier_llm_input_price_2024_06"], by_id["frontier_llm_output_price_2024_06"]),
    }


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS and len(w) > 2}


def _tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def _retrieve(idea: str, cutoff: int, attempts: list[dict[str, Any]]) -> list[tuple[int, dict[str, Any]]]:
    query = _words(idea)
    scored = []
    for attempt in attempts:
        if attempt["year"] > cutoff:
            continue  # temporal guard: no future evidence
        tag_words = _words(" ".join(attempt["idea_tags"]))
        score = len(query & tag_words)
        if score >= 2 or (score == 1 and len(query & _words(attempt["summary"])) >= 2):
            scored.append((score, attempt))
    scored.sort(key=lambda pair: (-pair[0], -pair[1]["year"], pair[1]["name"]))
    return scored


def _decide(matches: list[dict[str, Any]], cutoff: int) -> tuple[str, float]:
    if not matches:
        return "insufficient_evidence", 0.2
    if any(m["outcome"] == "succeeded" for m in matches):
        return "already_exists", 0.7
    recent_failures = [m for m in matches if m["year"] >= cutoff - 5]
    if recent_failures:
        return "too_early", min(0.9, 0.5 + 0.1 * len(recent_failures))
    return "almost", 0.45


def _attempt_out(a: dict[str, Any]) -> dict[str, Any]:
    keys = ("name", "year", "type", "outcome", "summary", "source_url", "source_title")
    return {k: a[k] for k in keys}


def make_stub(config: AblationConfig) -> AnalyzeFn:
    attempts = load_attempts()
    prices = _price_table()
    cache: dict[tuple[str, int], tuple[dict[str, Any], float]] = {}

    def call(tier: str, step: str, context_tokens: int, models: list[dict[str, Any]], trace: list[dict[str, Any]]) -> None:
        p_in, p_out = prices[tier]
        cost = (context_tokens * p_in + OUTPUT_TOKENS * p_out) / 1_000_000
        models.append({"name": f"stub-{tier}", "tier": tier, "tokens_in": context_tokens,
                       "tokens_out": OUTPUT_TOKENS, "cost_usd": round(cost, 8)})
        trace.append({"step": step, "status": "ok", "detail": f"stub {tier}",
                      "tokens": context_tokens + OUTPUT_TOKENS, "cost_usd": round(cost, 8), "latency_ms": 0})

    def strong_only_cost(full_tokens: int) -> float:
        p_in, p_out = prices["strong"]
        return len(AGENTS) * (full_tokens * p_in + OUTPUT_TOKENS * p_out) / 1_000_000

    def analyze(idea: str, cutoff_year: int) -> dict[str, Any]:
        key = (idea, cutoff_year)
        if config.cache and key in cache:
            stored, baseline = cache[key]
            hit = dict(stored)
            hit["cost_panel"] = {**stored["cost_panel"], "models": [], "total_cost_usd": 0.0,
                                 "saved_usd": round(baseline, 8), "cache_hits": 1}
            hit["trace"] = [{"step": "cache", "status": "ok", "detail": "exact hit",
                             "tokens": 0, "cost_usd": 0.0, "latency_ms": 0}]
            return hit

        scored = _retrieve(idea, cutoff_year, attempts)
        matches = [a for _, a in scored]
        visible = [a for a in attempts if a["year"] <= cutoff_year]
        full_tokens = _tokens(" ".join(a["summary"] for a in visible)) + _tokens(idea)
        used = matches[:SHRUNK_TOP_K] if config.retrieval_shrink else matches
        ctx_tokens = (_tokens(" ".join(a["summary"] for a in used)) + _tokens(idea)
                      if config.retrieval_shrink else full_tokens)
        label, confidence = _decide(used, cutoff_year)

        models: list[dict[str, Any]] = []
        trace: list[dict[str, Any]] = []
        worker = "small" if config.routing else "strong"
        call(worker, "historian", ctx_tokens, models, trace)
        call(worker, "coroner", ctx_tokens, models, trace)
        if config.checks:
            call("small", "judge", ctx_tokens, models, trace)
            if confidence < CHECK_CONFIDENCE:
                call("strong", "judge_escalation", ctx_tokens, models, trace)
                call("strong", "critic", ctx_tokens, models, trace)
            else:
                trace.append({"step": "critic", "status": "skipped", "detail": "check passed",
                              "tokens": 0, "cost_usd": 0.0, "latency_ms": 0})
        else:
            call("strong", "judge", ctx_tokens, models, trace)
            call("strong", "critic", ctx_tokens, models, trace)

        total = sum(m["cost_usd"] for m in models)
        baseline = strong_only_cost(full_tokens)
        result = {
            "run_id": "stub-" + hashlib.sha256(f"{idea}|{cutoff_year}".encode()).hexdigest()[:16],
            "status": "complete", "demo": True, "idea": idea, "mode": "verdict",
            "verdict": {"label": label, "confidence": confidence,
                        "summary": f"Stub rule over {len(used)} seed attempts dated <= {cutoff_year}.",
                        "counterargument": "Stub output; keyword rule, no reasoning."},
            "attempts": [_attempt_out(a) for a in used],
            "blockers": [{**b, "attempt_name": a["name"], "status": "unknown", "evidence": None}
                         for a in used for b in a["blockers"]],
            "wake_conditions": [], "competitors": [], "founder_brief": None,
            "cost_panel": {"models": models, "total_cost_usd": round(total, 8),
                           "saved_usd": round(max(0.0, baseline - total), 8),
                           "cache_hits": 0, "latency_ms": 0},
            "trace": trace,
        }
        if config.cache:
            cache[key] = (result, baseline)
        return result

    return analyze
