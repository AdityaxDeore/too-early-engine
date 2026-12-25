"""Temporal-cutoff eval cases: load and validate."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from data.ingest.schema import OUTCOMES, VERDICT_LABELS, is_https_url

CASES_PATH = Path(__file__).resolve().parent / "cases.json"


@dataclass(frozen=True)
class EvalCase:
    id: str
    idea: str
    cutoff_year: int
    expected_label: str
    recognition_contamination: bool
    evidence: tuple[dict[str, Any], ...]


def validate_case(raw: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("id", "idea"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            errors.append(f"{key} missing")
    cutoff = raw.get("cutoff_year")
    if not isinstance(cutoff, int):
        errors.append("cutoff_year must be int")
    if raw.get("expected_label") not in VERDICT_LABELS:
        errors.append(f"bad expected_label {raw.get('expected_label')!r}")
    if not isinstance(raw.get("recognition_contamination"), bool):
        errors.append("recognition_contamination must be bool")
    evidence = raw.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        errors.append("evidence must be a non-empty list")
        return errors
    for ev in evidence:
        if not is_https_url(ev.get("source_url")):
            errors.append(f"evidence {ev.get('name')!r} lacks https source_url")
        if ev.get("outcome") not in OUTCOMES:
            errors.append(f"evidence {ev.get('name')!r} bad outcome")
        if isinstance(cutoff, int) and isinstance(ev.get("year"), int) and ev["year"] < cutoff - 1:
            errors.append(f"evidence {ev.get('name')!r} predates cutoff; it must be later history")
    return errors


def load_cases(path: Path = CASES_PATH) -> list[EvalCase]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    cases = []
    for item in raw["cases"]:
        errors = validate_case(item)
        if errors:
            raise ValueError(f"case {item.get('id')!r}: {errors}")
        cases.append(
            EvalCase(
                id=item["id"],
                idea=item["idea"],
                cutoff_year=item["cutoff_year"],
                expected_label=item["expected_label"],
                recognition_contamination=item["recognition_contamination"],
                evidence=tuple(item["evidence"]),
            )
        )
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate case ids")
    return cases
