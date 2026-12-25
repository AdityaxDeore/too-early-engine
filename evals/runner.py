"""Run an AnalysisResult-producing callable over the temporal-cutoff set.

The callable receives (idea, cutoff_year) and must only use evidence dated
on or before cutoff_year. Latency is wall clock measured here.

CLI: python -m evals.runner --stub            (offline harness smoke)
     python -m evals.runner --engine --out evals/reports  (real engine, demo mode)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import time
from pathlib import Path
from typing import Any, Callable, Sequence

from evals.cases import EvalCase, load_cases
from evals.scoring import CaseScore, aggregate, score_case, score_to_dict

AnalyzeFn = Callable[[str, int], dict[str, Any]]


def run_eval(analyze: AnalyzeFn, cases: Sequence[EvalCase], repeats: int = 1) -> list[CaseScore]:
    """Call `analyze` per case (repeats>1 re-asks the same questions, e.g. to exercise caches).

    A callable that raises is scored as a failed, schema-invalid answer rather
    than aborting the run, so a flaky provider shows up in the numbers.
    """
    scores: list[CaseScore] = []
    for _ in range(max(1, repeats)):
        for case in cases:
            start = time.perf_counter()
            try:
                result: Any = analyze(case.idea, case.cutoff_year)
            except Exception as exc:  # noqa: BLE001 - recorded, not hidden
                result = {"error": f"{type(exc).__name__}: {exc}"}
            elapsed_ms = (time.perf_counter() - start) * 1000
            scores.append(score_case(case, result, elapsed_ms))
    return scores


def render_markdown(report: dict[str, Any]) -> str:
    """Human-readable report: headline numbers first, then every case."""
    s = report["summary"]
    lines = [
        f"# Temporal-cutoff eval: {report['callable']}",
        "",
        f"Measured {report['generated']} on {s['n']} cases. Labels: {report['label_rule']}",
        "",
        "| Metric | Value |",
        "| --- | --- |",
    ]
    for key in ("accuracy", "directional_accuracy", "abstain_rate", "accuracy_low_contamination", "schema_valid_rate"):
        lines.append(f"| {key} | {s[key]} |")
    lines += ["", "| Case | Cutoff | Expected | Predicted | Correct |", "| --- | --- | --- | --- | --- |"]
    for c in report["cases"]:
        lines.append(f"| {c['case_id']} | {c['cutoff_year']} | {c['expected']} | {c['predicted']} | {'yes' if c['correct'] else 'no'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Temporal-cutoff eval runner")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--stub", action="store_true", help="offline stub (smokes the harness only)")
    source.add_argument("--engine", action="store_true", help="the real engine in deterministic demo mode")
    parser.add_argument("--out", type=Path, help="write engine_temporal.json/.md here (engine only)")
    args = parser.parse_args(argv)
    cases = load_cases()
    if args.stub:
        from evals.ablation_config import CONFIGS
        from evals.stub import make_stub

        scores = run_eval(make_stub(CONFIGS[0]), cases)
        print(json.dumps({"summary": aggregate(scores), "cases": [score_to_dict(s) for s in scores]}, indent=2))
        return 0
    from evals.engine_adapter import CALLABLE_NAME, engine_analyze

    scores = run_eval(engine_analyze, cases)
    cutoffs = {c.id: c.cutoff_year for c in cases}
    report = {
        "callable": CALLABLE_NAME,
        "demo": True,
        "generated": dt.date.today().isoformat(),
        "label_rule": "exact label match; directional = early (too_early/almost) vs ready (now/already_exists).",
        "summary": aggregate(scores),
        "cases": [{**score_to_dict(s), "cutoff_year": cutoffs[s.case_id]} for s in scores],
    }
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "engine_temporal.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (args.out / "engine_temporal.md").write_text(render_markdown(report), encoding="utf-8")
    print(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
