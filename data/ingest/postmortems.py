"""Startup post-mortem registry loader.

Reads a local CSV or JSON registry (e.g. an exported post-mortem list) with
columns: name, year, outcome?, summary?, reasons (";"-separated), source_url,
source_title?. Rows without a valid https source_url or year are dropped,
never patched. Reasons become blockers with quote=null (registry text is a
paraphrase, not a verified verbatim quote).

CLI: python -m data.ingest.postmortems path/to/registry.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Iterable

from data.ingest.blockers import classify_reason
from data.ingest.schema import OUTCOMES, is_https_url, validate_attempt


def _reasons(value: Any) -> list[str]:
    if isinstance(value, list):
        items = value
    elif isinstance(value, str):
        items = value.split(";")
    else:
        items = []
    return [str(r).strip() for r in items if str(r).strip()]


def normalise_row(row: dict[str, Any]) -> dict[str, Any] | None:
    name = str(row.get("name") or "").strip()
    url = str(row.get("source_url") or "").strip()
    try:
        year = int(str(row.get("year") or "").strip())
    except ValueError:
        return None
    if not name or not is_https_url(url):
        return None
    outcome = str(row.get("outcome") or "failed").strip().lower()
    reasons = _reasons(row.get("reasons"))
    attempt = {
        "name": name,
        "year": year,
        "type": "startup",
        "outcome": outcome if outcome in OUTCOMES else "unknown",
        "summary": str(row.get("summary") or "").strip() or f"{name} startup post-mortem.",
        "idea_tags": [t.strip().lower() for t in str(row.get("tags") or "").split(";") if t.strip()],
        "blockers": [{"kind": classify_reason(r), "detail": r, "quote": None} for r in reasons],
        "source_url": url,
        "source_title": str(row.get("source_title") or "").strip() or name,
    }
    return attempt if not validate_attempt(attempt) else None


def read_registry(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("JSON registry must be a list of rows")
        return data
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    raise ValueError(f"unsupported registry format: {path.suffix}")


def load_registry(path: Path) -> tuple[list[dict[str, Any]], int]:
    """Return (valid attempts, number of dropped rows)."""
    rows: Iterable[dict[str, Any]] = read_registry(path)
    kept, dropped = [], 0
    for row in rows:
        attempt = normalise_row(row) if isinstance(row, dict) else None
        if attempt is None:
            dropped += 1
        else:
            kept.append(attempt)
    return kept, dropped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Normalise a startup post-mortem registry")
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        kept, dropped = load_registry(args.path)
    except (OSError, ValueError) as exc:
        print(f"postmortems: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(kept, indent=2))
    print(f"kept={len(kept)} dropped={dropped}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
