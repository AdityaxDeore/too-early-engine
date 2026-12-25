"""Seed-schema constants and validators shared by seed files and ingest normalisers.

Values mirror the frozen contract in docs/CONTRACTS.md.
"""

from __future__ import annotations

import datetime as dt
from typing import Any
from urllib.parse import urlparse

ATTEMPT_TYPES = frozenset({"startup", "patent", "paper", "product"})
OUTCOMES = frozenset({"failed", "discontinued", "succeeded", "unknown"})
BLOCKER_KINDS = frozenset(
    {"battery", "cost", "compute", "law", "demand", "distribution", "tech", "other"}
)
VERDICT_LABELS = frozenset(
    {"now", "almost", "too_early", "already_exists", "insufficient_evidence"}
)

MIN_YEAR = 1800
MAX_YEAR = dt.date.today().year

ATTEMPT_KEYS = frozenset(
    {
        "name", "year", "type", "outcome", "summary", "idea_tags",
        "blockers", "source_url", "source_title",
    }
)
METRIC_REQUIRED = ("id", "metric", "value", "unit", "as_of", "source_url")


def is_https_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc) and " " not in value


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def validate_blocker(blocker: Any) -> list[str]:
    if not isinstance(blocker, dict):
        return ["blocker is not an object"]
    errors: list[str] = []
    if blocker.get("kind") not in BLOCKER_KINDS:
        errors.append(f"bad blocker kind {blocker.get('kind')!r}")
    if not _nonempty_str(blocker.get("detail")):
        errors.append("blocker detail missing")
    if "quote" not in blocker:
        errors.append("blocker quote key missing (use null)")
    elif blocker["quote"] is not None and not _nonempty_str(blocker["quote"]):
        errors.append("blocker quote must be null or a non-empty string")
    return errors


def validate_attempt(row: Any) -> list[str]:
    """Return a list of problems; empty list means the row is valid."""
    if not isinstance(row, dict):
        return ["row is not an object"]
    errors: list[str] = []
    missing = ATTEMPT_KEYS - row.keys()
    if missing:
        errors.append(f"missing keys {sorted(missing)}")
    if not _nonempty_str(row.get("name")):
        errors.append("name missing")
    year = row.get("year")
    if not isinstance(year, int) or isinstance(year, bool) or not MIN_YEAR <= year <= MAX_YEAR:
        errors.append(f"year not sane: {year!r}")
    if row.get("type") not in ATTEMPT_TYPES:
        errors.append(f"bad type {row.get('type')!r}")
    if row.get("outcome") not in OUTCOMES:
        errors.append(f"bad outcome {row.get('outcome')!r}")
    if not _nonempty_str(row.get("summary")):
        errors.append("summary missing")
    tags = row.get("idea_tags")
    if not isinstance(tags, list) or not all(_nonempty_str(t) for t in tags):
        errors.append("idea_tags must be a list of strings")
    blockers = row.get("blockers")
    if not isinstance(blockers, list):
        errors.append("blockers must be a list")
    else:
        for blocker in blockers:
            errors.extend(validate_blocker(blocker))
    if not is_https_url(row.get("source_url")):
        errors.append("source_url must be an https URL")
    if not _nonempty_str(row.get("source_title")):
        errors.append("source_title missing")
    return errors


def validate_metric(row: Any) -> list[str]:
    if not isinstance(row, dict):
        return ["metric is not an object"]
    errors = [f"missing {k}" for k in METRIC_REQUIRED if k not in row]
    value = row.get("value")
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        errors.append("value must be numeric")
    if not _nonempty_str(row.get("unit")):
        errors.append("unit missing")
    try:
        as_of = dt.date.fromisoformat(str(row.get("as_of")))
        if as_of > dt.date.today():
            errors.append("as_of is in the future")
    except ValueError:
        errors.append("as_of must be YYYY-MM-DD")
    if not is_https_url(row.get("source_url")):
        errors.append("source_url must be an https URL")
    errors.extend(validate_binding(row))
    return errors


def _str_list(value: Any) -> bool:
    return isinstance(value, list) and all(_nonempty_str(v) for v in value)


def _iso_date(value: Any) -> bool:
    try:
        return dt.date.fromisoformat(str(value)) <= dt.date.today()
    except ValueError:
        return False


def validate_binding(row: dict[str, Any]) -> list[str]:
    """Fields that let the engine bind a metric to a blocker. No kinds => trend-only metric."""
    errors: list[str] = []
    if "kind" in row:
        errors.append("use kinds[] (list), not kind")
    kinds = row.get("kinds")
    if kinds is None:
        return errors
    if not _str_list(kinds) or not kinds or any(k not in BLOCKER_KINDS for k in kinds):
        errors.append("kinds must be a non-empty list of blocker kinds")
    if not _str_list(row.get("keywords")) or not row.get("keywords"):
        errors.append("a metric with kinds needs domain keywords (idea-tag phrases)")
    if "detail_terms" in row and not _str_list(row["detail_terms"]):
        errors.append("detail_terms must be a list of strings")
    if not isinstance(row.get("higher_is_better"), bool):
        errors.append("a metric with kinds must state higher_is_better")
    if row.get("threshold") is not None:
        if not is_https_url(row.get("threshold_source_url")) or not _nonempty_str(row.get("threshold_note")):
            errors.append("threshold needs threshold_source_url and threshold_note")
    for point in row.get("history") or []:
        if not isinstance(point, dict):
            errors.append("history point is not an object")
            continue
        value = point.get("value")
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            errors.append("history value must be numeric")
        if not _iso_date(point.get("as_of")):
            errors.append("history as_of must be a past YYYY-MM-DD date")
        if not is_https_url(point.get("source_url")) or not _nonempty_str(point.get("label")):
            errors.append("history point needs label and https source_url")
    return errors
