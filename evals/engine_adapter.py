"""Run the real engine (deterministic demo mode, zero keys) under a temporal cutoff.

For a case with cutoff year C the engine sees only:
- attempts launched before C (year < C);
- each metric as it stood at C: its own value if dated on or before C, else
  its latest sourced history point on or before C (that point's date, value
  and source); metrics with nothing on or before C are dropped.

Known leakage, reported rather than hidden: an attempt launched before C
keeps its final outcome even if it only failed after C, and blocker text is
written with hindsight. Thresholds are levels, not dated facts, and are kept.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

from data.ingest.seed import load_attempts, load_metrics

try:
    import too_early_engine  # noqa: F401
except ImportError:  # running from the repo root without the engine installed
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "engine"))

from too_early_engine import AnalyzeRequest, Engine, Settings  # noqa: E402
from too_early_engine.corpus import Corpus, build_corpus  # noqa: E402

CALLABLE_NAME = "too-early-engine (demo mode, temporal cutoff)"


def _year(date: Any) -> int | None:
    text = str(date or "")
    return int(text[:4]) if text[:4].isdigit() else None


def metric_at(row: dict[str, Any], cutoff_year: int) -> dict[str, Any] | None:
    """The metric row as it stood at the cutoff, or None if nothing sourced predates it."""
    history = [p for p in row.get("history") or [] if (_year(p.get("as_of")) or 9999) <= cutoff_year]
    year = _year(row.get("as_of"))
    if year is not None and year <= cutoff_year:
        return {**row, "history": history}
    if not history:
        return None
    latest = max(history, key=lambda p: str(p["as_of"]))
    earlier = [p for p in history if p is not latest]
    return {**row, "value": latest["value"], "as_of": latest["as_of"], "source_url": latest["source_url"], "history": earlier}


def corpus_at(cutoff_year: int) -> Corpus:
    attempts = [a for a in load_attempts() if isinstance(a.get("year"), int) and a["year"] < cutoff_year]
    metrics = [m for m in (metric_at(row, cutoff_year) for row in load_metrics()) if m is not None]
    return build_corpus(attempts, metrics, "custom")


def engine_analyze(idea: str, cutoff_year: int) -> dict[str, Any]:
    engine = Engine(Settings(force_demo=True), corpus=corpus_at(cutoff_year))
    result = asyncio.run(engine.analyze(AnalyzeRequest(idea=idea, mode="verdict")))
    return result.model_dump(mode="json")
