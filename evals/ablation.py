"""5-config cost ablation: run the eval set under each config, write JSON + markdown.

A technique "stays" only if accuracy holds: config accuracy must be within
`tolerance` of the strong-only baseline. All numbers are measured from the
callable's own AnalysisResult cost panels plus runner wall-clock latency.

CLI (offline smoke): python -m evals.ablation --stub [--out evals/reports]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable, Sequence

from evals.ablation_config import CONFIGS, AblationConfig
from evals.cases import EvalCase, load_cases
from evals.runner import AnalyzeFn, run_eval
from evals.scoring import aggregate

DEFAULT_OUT = Path(__file__).resolve().parent / "reports"
Factory = Callable[[AblationConfig], AnalyzeFn]


def run_ablation(
    factory: Factory,
    cases: Sequence[EvalCase],
    *,
    callable_name: str,
    demo: bool,
    repeats: int = 2,
    tolerance: float = 0.02,
    configs: Sequence[AblationConfig] = CONFIGS,
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for config in configs:
        summary = aggregate(run_eval(factory(config), cases, repeats=repeats))
        rows.append({"config": asdict(config), **summary})

    base = rows[0]
    for row in rows:
        row["cost_vs_baseline_pct"] = (
            round(100 * (row["total_cost_usd"] - base["total_cost_usd"]) / base["total_cost_usd"], 2)
            if base["total_cost_usd"] else None
        )
        row["tokens_vs_baseline_pct"] = (
            round(100 * (row["total_tokens"] - base["total_tokens"]) / base["total_tokens"], 2)
            if base["total_tokens"] else None
        )
        row["accuracy_holds"] = row["accuracy"] >= base["accuracy"] - tolerance
    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "callable": callable_name,
        "demo": demo,
        "n_cases": len(cases),
        "repeats": repeats,
        "tolerance": tolerance,
        "configs": rows,
    }


def _fmt(value: Any, spec: str = "") -> str:
    return "—" if value is None else format(value, spec)


def render_markdown(report: dict[str, Any]) -> str:
    lines = [f"# Cost ablation — {report['callable']}", ""]
    if report["demo"]:
        lines += [
            "> **STUB RUN.** Numbers come from the offline demo stub's own deterministic",
            "> accounting. They smoke-test the harness and are not model measurements.",
            "",
        ]
    lines += [
        f"Generated {report['generated_at']} · {report['n_cases']} cases × {report['repeats']} repeats"
        f" · accuracy tolerance {report['tolerance']}",
        "",
        "| Config | Accuracy | Directional | Low-contam acc | Abstain | Schema valid"
        " | Cost USD | Δ cost | Tokens | Δ tokens | Cache hits | p50 ms | p95 ms | Accuracy holds |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in report["configs"]:
        lines.append(
            f"| {row['config']['name']} | {_fmt(row['accuracy'], '.3f')} | {_fmt(row['directional_accuracy'], '.3f')}"
            f" | {_fmt(row['accuracy_low_contamination'], '.3f')} (n={row['n_low_contamination']})"
            f" | {_fmt(row['abstain_rate'], '.3f')} | {_fmt(row['schema_valid_rate'], '.3f')}"
            f" | {row['total_cost_usd']:.6f} | {_fmt(row['cost_vs_baseline_pct'], '+.1f')}%"
            f" | {row['total_tokens']} | {_fmt(row['tokens_vs_baseline_pct'], '+.1f')}%"
            f" | {row['cache_hits']} | {row['latency_ms_p50']} | {row['latency_ms_p95']}"
            f" | {'yes' if row['accuracy_holds'] else 'no'} |"
        )
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / "ablation.json", out_dir / "ablation.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="5-config cost ablation")
    parser.add_argument("--stub", action="store_true", help="use the offline demo stub")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args(argv)
    if not args.stub:
        parser.error("only --stub is wired here; call run_ablation() with an engine factory for real runs")
    from evals.stub import make_stub

    report = run_ablation(make_stub, load_cases(), callable_name="demo-stub", demo=True, repeats=args.repeats)
    json_path, md_path = write_report(report, args.out)
    print(render_markdown(report))
    print(f"wrote {json_path} and {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
