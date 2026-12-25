"""Render a Too Early Engine AnalysisResult (CONTRACTS v1) as a one-page markdown brief.

Pure stdlib. Honesty rules enforced here, not just in prompts:
- Claims without a ``source_url`` are omitted, never shown unsourced.
- Quotes are shown only when the engine returned one (never paraphrased into quotes).
- Demo results are labelled at the top.

CLI: ``python founder_brief.py result.json [-o brief.md]`` (``-`` reads stdin).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

MAX_ATTEMPTS = 6
MAX_BLOCKERS = 6
MAX_COMPETITORS = 5

STATUS_MARK = {
    "cleared": "cleared",
    "almost": "almost",
    "still_blocked": "still blocked",
    "unknown": "unknown",
    "met": "met",
    "near": "near",
    "unmet": "unmet",
}

VERDICT_LABEL = {
    "now": "Now: the blockers look cleared",
    "almost": "Almost: some blockers are close to clearing",
    "too_early": "Too early: key blockers still hold",
    "already_exists": "Already exists: live products cover this",
    "insufficient_evidence": "Insufficient evidence: not enough sourced data to judge",
}


class BriefError(ValueError):
    """Raised when the input is not a usable AnalysisResult."""


def _text(value: Any) -> str:
    """Single-line, pipe-safe text for markdown tables and bullets."""
    if value is None:
        return ""
    return " ".join(str(value).split()).replace("|", "\\|")


def _link(title: Any, url: Any) -> str:
    label = _text(title) or "source"
    return f"[{label}]({url})" if _is_url(url) else ""


def _is_url(url: Any) -> bool:
    return isinstance(url, str) and url.startswith(("https://", "http://"))


def _items(result: Mapping[str, Any], key: str) -> list[Mapping[str, Any]]:
    value = result.get(key) or []
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise BriefError(f"'{key}' must be a list")
    return [v for v in value if isinstance(v, Mapping)]


def _header(result: Mapping[str, Any]) -> list[str]:
    lines = [f"# Founder brief: {_text(result.get('idea')) or 'ideas matched to your profile'}", ""]
    if result.get("demo"):
        lines += [
            "> **Demo result.** Generated offline from seed data with deterministic "
            "extractive answers, not a live AI analysis.",
            "",
        ]
    if result.get("status") == "partial":
        lines += ["> **Partial result.** A provider failed mid-run; some sections may be empty.", ""]
    return lines


def _verdict(result: Mapping[str, Any]) -> list[str]:
    verdict = result.get("verdict")
    if not isinstance(verdict, Mapping):
        return ["## Verdict", "", "No verdict returned.", ""]
    label = VERDICT_LABEL.get(str(verdict.get("label")), _text(verdict.get("label")) or "unknown")
    lines = ["## Verdict", "", f"**{label}**"]
    confidence = verdict.get("confidence")
    if isinstance(confidence, (int, float)):
        lines[-1] += f" · confidence {confidence:.0%}"
    lines.append("")
    if verdict.get("summary"):
        lines += [_text(verdict["summary"]), ""]
    if verdict.get("counterargument"):
        lines += [f"**Strongest case against:** {_text(verdict['counterargument'])}", ""]
    return lines


def _attempts(result: Mapping[str, Any]) -> list[str]:
    rows = [a for a in _items(result, "attempts") if _is_url(a.get("source_url"))]
    if not rows:
        return []
    lines = ["## Earlier attempts", "", "| Year | Attempt | Outcome | Source |", "| --- | --- | --- | --- |"]
    for a in sorted(rows, key=lambda a: a.get("year") or 0)[:MAX_ATTEMPTS]:
        lines.append(
            f"| {_text(a.get('year')) or '?'} | {_text(a.get('name'))} | "
            f"{_text(a.get('outcome')) or 'unknown'} | {_link(a.get('source_title'), a['source_url'])} |"
        )
    return lines + [""]


def _blockers(result: Mapping[str, Any]) -> list[str]:
    lines: list[str] = []
    for b in _items(result, "blockers")[:MAX_BLOCKERS]:
        evidence = b.get("evidence") if isinstance(b.get("evidence"), Mapping) else {}
        status = STATUS_MARK.get(str(b.get("status")), "unknown")
        line = f"- **{_text(b.get('kind')) or 'other'}** ({status}): {_text(b.get('detail'))}"
        if b.get("quote"):
            line += f' Quote: "{_text(b["quote"])}"'
        if _is_url(evidence.get("source_url")):
            metric = " ".join(filter(None, [_text(evidence.get("metric")), _text(evidence.get("value"))]))
            as_of = f" as of {_text(evidence['as_of'])}" if evidence.get("as_of") else ""
            line += f" Today: {metric}{as_of} ({_link('evidence', evidence['source_url'])})."
        lines.append(line)
    return ["## Why it failed, and whether that still holds", "", *lines, ""] if lines else []


def _competitors(result: Mapping[str, Any]) -> list[str]:
    rows = [c for c in _items(result, "competitors") if _is_url(c.get("source_url"))]
    lines = [
        f"- **{_text(c.get('name'))}** ({_text(c.get('status')) or 'unknown'}): "
        f"{_text(c.get('weakness')) or 'no sourced weakness'} ({_link('source', c['source_url'])})"
        for c in rows[:MAX_COMPETITORS]
    ]
    return ["## Competitors and their weak points", "", *lines, ""] if lines else []


def _founder(result: Mapping[str, Any]) -> list[str]:
    brief = result.get("founder_brief")
    if not isinstance(brief, Mapping):
        return ["## Founder plan", "", "Not available: run the engine in founder mode.", ""]
    lines = ["## Founder plan", ""]
    improvements = [i for i in brief.get("improvements") or [] if i]
    if improvements:
        lines += ["**Improvements tied to weaknesses**", ""]
        lines += [f"{n}. {_text(i)}" for n, i in enumerate(improvements[:3], start=1)] + [""]
    if brief.get("twist"):
        lines += [f"**Twist from a cleared blocker:** {_text(brief['twist'])}", ""]
    experiment = brief.get("first_experiment")
    if isinstance(experiment, Mapping) and experiment.get("test"):
        lines += [
            "**First cheap experiment**",
            "",
            f"- Test: {_text(experiment.get('test'))}",
            f"- Ask: {_text(experiment.get('audience')) or 'not specified'}",
            f"- Stop if: {_text(experiment.get('kill_criterion')) or 'not specified'}",
            "",
        ]
    matched = [m for m in brief.get("matched_ideas") or [] if m]
    if matched:
        lines += ["**Matched old ideas:** " + "; ".join(_text(m) for m in matched[:5]), ""]
    return lines


def _wake(result: Mapping[str, Any]) -> list[str]:
    lines = []
    for w in _items(result, "wake_conditions"):
        source = f" ({_link('source', w['source_url'])})" if _is_url(w.get("source_url")) else ""
        lines.append(
            f"- {_text(w.get('metric'))}: needs {_text(w.get('threshold'))}, "
            f"now {_text(w.get('current')) or 'unknown'} "
            f"({STATUS_MARK.get(str(w.get('status')), 'unknown')}){source}"
        )
    return ["## Wake-up conditions", "", *lines, ""] if lines else []


def _footer(result: Mapping[str, Any]) -> list[str]:
    panel = result.get("cost_panel") if isinstance(result.get("cost_panel"), Mapping) else {}
    cost = panel.get("total_cost_usd")
    cost_text = f"${cost:.4f}" if isinstance(cost, (int, float)) else "n/a"
    return [
        "---",
        "",
        f"Run `{_text(result.get('run_id')) or 'unknown'}` · cost {cost_text}. "
        "This brief shows sourced evidence, not a promise that the startup will succeed.",
        "",
    ]


def render_brief(result: Mapping[str, Any]) -> str:
    """Return the one-page markdown brief for an AnalysisResult mapping."""
    if not isinstance(result, Mapping) or "idea" not in result:
        raise BriefError("input is not an AnalysisResult (missing 'idea')")
    sections = (_header, _verdict, _founder, _blockers, _attempts, _competitors, _wake, _footer)
    lines: list[str] = []
    for section in sections:
        lines += section(result)
    return "\n".join(lines).rstrip() + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render an AnalysisResult JSON as a founder brief.")
    parser.add_argument("input", help="AnalysisResult JSON file, or - for stdin")
    parser.add_argument("-o", "--output", help="write markdown here instead of stdout")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        markdown = render_brief(json.loads(raw))
    except (OSError, json.JSONDecodeError, BriefError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.output:
        Path(args.output).write_text(markdown, encoding="utf-8")
    else:
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
