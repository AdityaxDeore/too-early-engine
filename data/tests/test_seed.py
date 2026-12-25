from collections import Counter

from data.ingest.schema import validate_attempt, validate_metric
from data.ingest.seed import load_attempts, load_metrics


def test_attempts_count_and_validity() -> None:
    attempts = load_attempts()
    assert len(attempts) >= 40
    problems = {a.get("name"): validate_attempt(a) for a in attempts}
    assert {k: v for k, v in problems.items() if v} == {}


def test_attempt_names_unique() -> None:
    names = Counter(a["name"] for a in load_attempts())
    assert [n for n, c in names.items() if c > 1] == []


def test_every_attempt_sourced_and_quotes_null_or_string() -> None:
    for attempt in load_attempts():
        assert attempt["source_url"].startswith("https://")
        for blocker in attempt["blockers"]:
            assert blocker["quote"] is None or (isinstance(blocker["quote"], str) and blocker["quote"])


def test_attempts_cover_success_and_failure() -> None:
    outcomes = Counter(a["outcome"] for a in load_attempts())
    assert outcomes["succeeded"] >= 10
    assert outcomes["failed"] + outcomes["discontinued"] >= 20


def test_metrics_count_and_validity() -> None:
    metrics = load_metrics()
    assert len(metrics) >= 15
    problems = {m.get("id"): validate_metric(m) for m in metrics}
    assert {k: v for k, v in problems.items() if v} == {}
    assert len({m["id"] for m in metrics}) == len(metrics)


def test_validator_rejects_bad_rows() -> None:
    bad = {
        "name": "X", "year": 3000, "type": "rumour", "outcome": "meh", "summary": "",
        "idea_tags": "nope", "blockers": [{"kind": "vibes", "detail": "", "quote": ""}],
        "source_url": "http://example.com", "source_title": "",
    }
    errors = " ".join(validate_attempt(bad))
    for fragment in ("year", "type", "outcome", "summary", "idea_tags", "kind", "quote", "source_url", "source_title"):
        assert fragment in errors
    assert "quote key missing" in " ".join(validate_attempt({"blockers": [{"kind": "cost", "detail": "d"}]}))


def test_metric_validator_rejects_future_and_unsourced() -> None:
    errors = validate_metric({"id": "x", "metric": "m", "value": "1", "unit": "", "as_of": "2999-01-01", "source_url": "ftp://x"})
    assert len(errors) == 4


def test_metrics_with_kinds_are_bound_to_a_domain() -> None:
    bound = [m for m in load_metrics() if m.get("kinds")]
    assert len(bound) >= 5
    assert all(m.get("keywords") for m in bound)


def test_binding_validator_requires_sources_for_history_and_threshold() -> None:
    row = {
        "id": "x", "metric": "m", "value": 1, "unit": "u", "as_of": "2024-01-01", "source_url": "https://a.org",
        "kinds": ["cost"], "keywords": [], "threshold": 2, "history": [{"as_of": "2010-01-01", "value": 3}],
    }
    errors = " ".join(validate_metric(row))
    for fragment in ("domain keywords", "higher_is_better", "threshold needs", "history point needs"):
        assert fragment in errors
    assert "kinds[]" in " ".join(validate_metric({**row, "kind": "cost"}))


def test_trend_only_metric_needs_no_binding() -> None:
    row = {"id": "x", "metric": "m", "value": 1, "unit": "u", "as_of": "2024-01-01", "source_url": "https://a.org"}
    assert validate_metric(row) == []
