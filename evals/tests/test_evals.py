import json
from pathlib import Path

import pytest

from data.ingest.seed import load_attempts
from evals.ablation import render_markdown, run_ablation, write_report
from evals.ablation_config import CONFIGS, AblationConfig
from evals.cases import load_cases, validate_case
from evals.runner import run_eval
from evals.scoring import aggregate, schema_errors, score_case
from evals.stub import make_stub


def _result(label: str, cost: float = 0.01, tokens: int = 100, hits: int = 0) -> dict:
    return {
        "verdict": {"label": label},
        "attempts": [{"name": "A", "source_url": "https://en.wikipedia.org/wiki/A"}],
        "blockers": [{"quote": None}],
        "cost_panel": {"models": [{"tokens_in": tokens, "tokens_out": 0}], "total_cost_usd": cost, "cache_hits": hits},
    }


def test_cases_load_and_cover_both_labels() -> None:
    cases = load_cases()
    assert len(cases) >= 30
    labels = {c.expected_label for c in cases}
    assert {"now", "too_early"} <= labels
    assert any(not c.recognition_contamination for c in cases)


def _rule_label(case) -> str:
    """Label rule from cases.json applied mechanically to a case's evidence years."""
    wins = sorted(ev["year"] - case.cutoff_year for ev in case.evidence if ev["outcome"] == "succeeded")
    first = wins[0] if wins else None
    if first is not None and first <= 2:
        return "now"
    if first is not None and first <= 5:
        return "almost"
    return "too_early"


def test_expected_labels_follow_the_label_rule() -> None:
    wrong = {c.id: (c.expected_label, _rule_label(c)) for c in load_cases() if c.expected_label != _rule_label(c)}
    assert wrong == {}


def test_low_contamination_subset_is_large_enough_to_report() -> None:
    low = [c for c in load_cases() if not c.recognition_contamination]
    assert len(low) >= 14
    assert {"now", "almost", "too_early"} <= {c.expected_label for c in low}
    assert all(ev["source_url"].startswith("https://") for c in low for ev in c.evidence)


def test_case_evidence_names_exist_in_seed_with_matching_facts() -> None:
    seed = {a["name"]: a for a in load_attempts()}
    for case in load_cases():
        for ev in case.evidence:
            assert ev["name"] in seed, ev["name"]
            assert (seed[ev["name"]]["year"], seed[ev["name"]]["outcome"]) == (ev["year"], ev["outcome"])
            assert seed[ev["name"]]["source_url"] == ev["source_url"]


def test_validate_case_rejects_pre_cutoff_evidence() -> None:
    raw = {"id": "x", "idea": "y", "cutoff_year": 2010, "expected_label": "now",
           "recognition_contamination": False,
           "evidence": [{"name": "old", "year": 1990, "outcome": "failed", "source_url": "https://x.org"}]}
    assert any("predates cutoff" in e for e in validate_case(raw))


def test_score_case_exact_directional_and_abstain() -> None:
    case = load_cases()[0]  # ereader-1998, too_early
    assert score_case(case, _result("too_early"), 1.0).correct
    almost = score_case(case, _result("almost"), 1.0)
    assert not almost.correct and almost.directional
    abstain = score_case(case, _result("insufficient_evidence"), 1.0)
    assert abstain.abstained and not abstain.directional


def test_schema_errors_flag_unsourced_and_bad_quotes() -> None:
    bad = _result("now")
    bad["attempts"].append({"name": "ghost", "source_url": None})
    bad["blockers"].append({"quote": 5})
    errors = schema_errors(bad)
    assert any("ghost" in e for e in errors) and any("quote" in e for e in errors)
    assert schema_errors("nope") == ["result is not an object"]


def test_runner_records_exceptions_as_failures() -> None:
    cases = load_cases()[:2]

    def broken(idea: str, cutoff: int) -> dict:
        raise RuntimeError("provider down")

    scores = run_eval(broken, cases)
    assert len(scores) == 2 and all(not s.correct and s.schema_errors for s in scores)


def test_aggregate_numbers() -> None:
    cases = load_cases()[:2]
    scores = [score_case(cases[0], _result("too_early", 0.02, 50), 10.0),
              score_case(cases[1], _result("now", 0.04, 150, hits=1), 30.0)]
    summary = aggregate(scores)
    assert summary["accuracy"] == 0.5
    assert summary["total_cost_usd"] == pytest.approx(0.06)
    assert summary["total_tokens"] == 200 and summary["cache_hits"] == 1
    assert summary["latency_ms_p50"] == 20.0
    with pytest.raises(ValueError):
        aggregate([])


def test_stub_never_uses_future_evidence_and_is_deterministic() -> None:
    analyze = make_stub(CONFIGS[0])
    for case in load_cases():
        result = analyze(case.idea, case.cutoff_year)
        assert all(a["year"] <= case.cutoff_year for a in result["attempts"])
        assert schema_errors(result) == []
    case = load_cases()[0]
    assert make_stub(CONFIGS[0])(case.idea, case.cutoff_year) == make_stub(CONFIGS[0])(case.idea, case.cutoff_year)


def test_stub_cache_hits_cost_nothing() -> None:
    analyze = make_stub(AblationConfig("c", cache=True))
    first = analyze("smart glasses with display", 2015)
    second = analyze("smart glasses with display", 2015)
    assert first["cost_panel"]["cache_hits"] == 0 and second["cost_panel"]["cache_hits"] == 1
    assert second["cost_panel"]["total_cost_usd"] == 0.0


def test_ablation_report_json_and_markdown(tmp_path: Path) -> None:
    report = run_ablation(make_stub, load_cases(), callable_name="demo-stub", demo=True, repeats=2)
    names = [row["config"]["name"] for row in report["configs"]]
    assert names == [c.name for c in CONFIGS]
    costs = [row["total_cost_usd"] for row in report["configs"]]
    assert costs[0] > 0 and all(isinstance(c, float) for c in costs)
    assert report["configs"][0]["cost_vs_baseline_pct"] == 0.0
    assert report["configs"][3]["cache_hits"] == len(load_cases())  # second repeat all cached
    json_path, md_path = write_report(report, tmp_path)
    assert json.loads(json_path.read_text())["callable"] == "demo-stub"
    markdown = md_path.read_text()
    assert "STUB RUN" in markdown and markdown.count("\n| ") == 1 + len(CONFIGS)
    assert "STUB RUN" not in render_markdown({**report, "demo": False})
