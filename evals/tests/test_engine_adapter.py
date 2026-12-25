"""The real engine under a temporal cutoff must not see the future."""

from __future__ import annotations

from evals.engine_adapter import corpus_at, engine_analyze, metric_at
from evals.runner import main
from evals.scoring import schema_errors

ROW = {
    "metric": "m", "value": 74, "unit": "%", "as_of": "2025-01-01", "source_url": "https://now.org",
    "history": [
        {"as_of": "1995-12-31", "value": 0.04, "source_url": "https://a.org", "label": "a"},
        {"as_of": "2005-12-31", "value": 16, "source_url": "https://b.org", "label": "b"},
    ],
}


def test_metric_is_revalued_at_the_cutoff() -> None:
    at = metric_at(ROW, 2008)
    assert at is not None and at["value"] == 16 and at["as_of"] == "2005-12-31" and at["source_url"] == "https://b.org"
    assert [p["value"] for p in at["history"]] == [0.04]
    assert metric_at(ROW, 1990) is None
    assert metric_at(ROW, 2026)["value"] == 74  # type: ignore[index]


def test_cutoff_hides_future_attempts_and_metrics() -> None:
    corpus = corpus_at(2000)
    assert corpus.attempts and all(a.year is not None and a.year < 2000 for a in corpus.attempts)
    assert all(int(m.as_of[:4]) <= 2000 for m in corpus.metrics)


def test_engine_eval_runs_offline_and_is_schema_valid() -> None:
    result = engine_analyze("smart glasses with a heads-up display", 2012)
    assert schema_errors(result) == [] and result["demo"] is True
    assert all(a["year"] < 2012 for a in result["attempts"])


def test_runner_writes_engine_report(tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert main(["--engine", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "engine_temporal.json").is_file() and (tmp_path / "engine_temporal.md").is_file()
