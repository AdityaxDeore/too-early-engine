"""OpenAlex works client + normaliser into the seed attempt schema.

Keyless by default. OPENALEX_MAILTO (optional) joins the polite pool;
OPENALEX_API_KEY (optional) is sent as `api_key` and never cached or logged.

CLI: python -m data.ingest.openalex "smart glasses" [--before 2015] [--limit 10]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from data.ingest.http import IngestError, SafeJsonClient
from data.ingest.schema import is_https_url

HOST = "api.openalex.org"
SUMMARY_CHARS = 400
MAX_LIMIT = 50


def reconstruct_abstract(inverted: dict[str, list[int]] | None) -> str:
    if not inverted:
        return ""
    positions = [(pos, word) for word, idxs in inverted.items() for pos in idxs]
    return " ".join(word for _, word in sorted(positions))


def _source_url(work: dict[str, Any]) -> str | None:
    doi = work.get("doi")
    if is_https_url(doi):
        return doi
    openalex_id = work.get("id")
    return openalex_id if is_https_url(openalex_id) else None


def normalise_work(work: dict[str, Any]) -> dict[str, Any] | None:
    """Return a seed-schema attempt, or None when the work is unsourced/undated."""
    title = (work.get("display_name") or work.get("title") or "").strip()
    year = work.get("publication_year")
    url = _source_url(work)
    if not title or not isinstance(year, int) or url is None:
        return None
    abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
    summary = abstract[:SUMMARY_CHARS].rstrip() if abstract else title
    tags = [
        t["display_name"].lower()
        for t in (work.get("topics") or work.get("concepts") or [])[:5]
        if isinstance(t, dict) and t.get("display_name")
    ]
    return {
        "name": title,
        "year": year,
        "type": "paper",
        "outcome": "unknown",
        "summary": summary,
        "idea_tags": tags,
        "blockers": [],
        "source_url": url,
        "source_title": f"{title} - OpenAlex",
    }


def search_works(
    query: str,
    *,
    before_year: int | None = None,
    limit: int = 10,
    client: SafeJsonClient | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"search": query, "per-page": max(1, min(limit, MAX_LIMIT))}
    if before_year is not None:
        params["filter"] = f"publication_year:<{before_year}"
    if mailto := os.environ.get("OPENALEX_MAILTO"):
        params["mailto"] = mailto
    if key := os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = key
    owned = client is None
    client = client or SafeJsonClient(HOST)
    try:
        payload = client.get_json("/works", params)
    finally:
        if owned:
            client.close()
    rows = (normalise_work(w) for w in payload.get("results", []))
    return [r for r in rows if r is not None]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Search OpenAlex works as seed attempts")
    parser.add_argument("query")
    parser.add_argument("--before", type=int, default=None, help="only works before this year")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        rows = search_works(args.query, before_year=args.before, limit=args.limit)
    except IngestError as exc:
        print(f"openalex: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
