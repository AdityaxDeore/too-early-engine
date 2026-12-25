"""Scout must bind blocker evidence by domain, never by blocker kind alone."""

from __future__ import annotations

from typing import Any

from too_early_engine.agents.scout import assess, match_metric
from too_early_engine.corpus import SeedMetric, build_corpus, load_corpus, parse_metrics
from too_early_engine.text import tokenize

GROCERY: dict[str, Any] = {
    "name": "Webvan", "year": 1996, "type": "startup", "outcome": "failed", "summary": "Online grocer.",
    "idea_tags": ["grocery delivery", "e-commerce"],
    "blockers": [
        {"kind": "cost", "detail": "Delivery economics did not work at low order volumes.", "quote": None},
        {"kind": "demand", "detail": "Too few households ordered groceries online.", "quote": None},
    ],
    "source_url": "https://en.wikipedia.org/wiki/Webvan", "source_title": "Webvan",
}
LLM_PRICE: dict[str, Any] = {
    "metric": "Small LLM input-token price", "value": 0.15, "unit": "USD per 1M tokens", "as_of": "2024-07-18",
    "source_url": "https://openai.com/", "kinds": ["cost"],
    "keywords": ["large language models", "chatbot"], "detail_terms": ["token", "inference"],
}
INTERNET: dict[str, Any] = {
    "metric": "Share of world population using the internet", "value": 74, "unit": "%", "as_of": "2025",
    "source_url": "https://en.wikipedia.org/wiki/Internet_access", "kinds": ["demand", "distribution"],
    "keywords": ["e-commerce", "grocery delivery"], "history": [{"as_of": "1995", "value": 0.04}],
}


def _metrics(*rows: dict[str, Any]) -> tuple[SeedMetric, ...]:
    return parse_metrics(list(rows))


def test_kind_only_metric_never_matches() -> None:
    corpus = build_corpus([GROCERY], [{**LLM_PRICE, "keywords": [], "detail_terms": []}], "custom")
    attempt = corpus.attempts[0]
    for blocker in attempt.blockers:
        assert match_metric(blocker.kind, blocker.detail, attempt, corpus.metrics) is None


def test_cross_domain_cost_rejected() -> None:
    corpus = build_corpus([GROCERY], [LLM_PRICE, INTERNET], "custom")
    attempt = corpus.attempts[0]
    cost = attempt.blockers[0]
    assert match_metric(cost.kind, cost.detail, attempt, corpus.metrics) is None


def test_domain_match_picks_metric() -> None:
    corpus = build_corpus([GROCERY], [LLM_PRICE, INTERNET], "custom")
    attempt = corpus.attempts[0]
    demand = attempt.blockers[1]
    metric = match_metric(demand.kind, demand.detail, attempt, corpus.metrics)
    assert metric is not None and metric.metric == INTERNET["metric"]


def test_detail_terms_required() -> None:
    chatbot = {**GROCERY, "name": "Bot", "idea_tags": ["chatbot"],
               "blockers": [{"kind": "cost", "detail": "Device price plus a subscription.", "quote": None}]}
    corpus = build_corpus([chatbot], [LLM_PRICE], "custom")
    attempt = corpus.attempts[0]
    assert match_metric("cost", attempt.blockers[0].detail, attempt, corpus.metrics) is None
    assert match_metric("cost", "Inference cost per answer was too high.", attempt, corpus.metrics) is not None


def test_history_before_first_point_is_unknown() -> None:
    (metric,) = _metrics({**INTERNET, "history": [{"as_of": "2005", "value": 16}]})
    status, rule = assess(metric, 1964)
    assert status == "unknown" and "no threshold or history" in rule


def test_history_gain_uses_latest_point_not_after_attempt() -> None:
    (metric,) = _metrics({**INTERNET, "history": [{"as_of": "1995", "value": 0.04}, {"as_of": "2010", "value": 30}]})
    assert assess(metric, 1996)[0] == "cleared"  # 74 / 0.04, baseline 1995
    assert assess(metric, 2012)[0] == "still_blocked"  # 74 / 30 < 3x, baseline 2010


def test_seed_corpus_every_match_shares_domain() -> None:
    corpus = load_corpus()
    assert corpus.origin == "seed"
    matched = 0
    for attempt in corpus.attempts:
        tags = [set(tokenize(t)) for t in attempt.idea_tags]
        for blocker in attempt.blockers:
            metric = match_metric(blocker.kind, blocker.detail, attempt, corpus.metrics)
            if metric is None:
                continue
            matched += 1
            assert blocker.kind in metric.kinds, (attempt.name, metric.metric)
            assert any(set(tokenize(k)) <= tag for k in metric.keywords for tag in tags), (attempt.name, metric.metric)
    assert matched > 0
