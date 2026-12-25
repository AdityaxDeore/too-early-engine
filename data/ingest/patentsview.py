"""USPTO PatentsView (PatentSearch API) client + normaliser.

Needs USPTO_API_KEY (sent as the X-Api-Key header). Without a key every call
returns [] and reports `skipped` instead of failing, so demo mode stays offline.

CLI: python -m data.ingest.patentsview "smart glasses" [--before 2015] [--limit 10]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from data.ingest.http import IngestError, SafeJsonClient

HOST = "search.patentsview.org"
PATH = "/api/v1/patent/"
FIELDS = ["patent_id", "patent_title", "patent_date", "patent_abstract", "assignees.assignee_organization"]
SUMMARY_CHARS = 400
MAX_LIMIT = 100


def api_key() -> str | None:
    return os.environ.get("USPTO_API_KEY") or None


def build_query(text: str, before_year: int | None) -> dict[str, Any]:
    clause: dict[str, Any] = {"_text_any": {"patent_title": text}}
    if before_year is None:
        return clause
    return {"_and": [clause, {"_lt": {"patent_date": f"{before_year}-01-01"}}]}


def normalise_patent(patent: dict[str, Any]) -> dict[str, Any] | None:
    pid = str(patent.get("patent_id") or "").strip()
    title = (patent.get("patent_title") or "").strip()
    date = str(patent.get("patent_date") or "")
    if not pid.isalnum() or not title or len(date) < 4 or not date[:4].isdigit():
        return None
    assignees = [
        a["assignee_organization"]
        for a in patent.get("assignees") or []
        if isinstance(a, dict) and a.get("assignee_organization")
    ]
    abstract = (patent.get("patent_abstract") or "").strip()
    owner = f" Assignee: {assignees[0]}." if assignees else ""
    return {
        "name": title,
        "year": int(date[:4]),
        "type": "patent",
        "outcome": "unknown",
        "summary": (abstract[:SUMMARY_CHARS].rstrip() or title) + owner,
        "idea_tags": [],
        "blockers": [],
        "source_url": f"https://patents.google.com/patent/US{pid}",
        "source_title": f"US{pid} - {title}",
    }


def search_patents(
    text: str,
    *,
    before_year: int | None = None,
    limit: int = 10,
    client: SafeJsonClient | None = None,
) -> dict[str, Any]:
    """Return {"status": "ok"|"skipped", "attempts": [...]}."""
    key = api_key()
    if key is None and client is None:
        return {"status": "skipped", "reason": "USPTO_API_KEY not set", "attempts": []}
    params = {
        "q": json.dumps(build_query(text, before_year)),
        "f": json.dumps(FIELDS),
        "o": json.dumps({"size": max(1, min(limit, MAX_LIMIT))}),
    }
    owned = client is None
    client = client or SafeJsonClient(HOST, headers={"X-Api-Key": key or ""})
    try:
        payload = client.get_json(PATH, params)
    finally:
        if owned:
            client.close()
    rows = (normalise_patent(p) for p in payload.get("patents") or [])
    return {"status": "ok", "attempts": [r for r in rows if r is not None]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Search USPTO PatentsView as seed attempts")
    parser.add_argument("query")
    parser.add_argument("--before", type=int, default=None)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        result = search_patents(args.query, before_year=args.before, limit=args.limit)
    except IngestError as exc:
        print(f"patentsview: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
