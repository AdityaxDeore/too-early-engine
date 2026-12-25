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
    return errors
