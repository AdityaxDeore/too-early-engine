"""Run an AnalysisResult-producing callable over the temporal-cutoff set.

The callable receives (idea, cutoff_year) and must only use evidence dated
on or before cutoff_year. Latency is wall clock measured here.

CLI (offline smoke): python -m evals.runner --stub
"""

from __future__ import annotations

import argparse
import json
import time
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Temporal-cutoff eval runner")
    parser.add_argument("--stub", action="store_true", help="use the offline demo stub (required for now)")
    args = parser.parse_args(argv)
    if not args.stub:
        parser.error("only --stub is wired here; pass a callable via run_eval() for real models")
    from evals.ablation_config import CONFIGS
    from evals.stub import make_stub

    scores = run_eval(make_stub(CONFIGS[0]), load_cases())
    print(json.dumps({"summary": aggregate(scores), "cases": [score_to_dict(s) for s in scores]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
