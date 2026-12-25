"""Latest eval reports: the cost ablation (contract) plus the real-engine temporal eval (additive key)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MAX_REPORT_BYTES = 2 * 1024 * 1024
TEMPORAL = "reports/engine_temporal.json"
PREFERRED = ("reports/ablation.json", "results/summary.json", "results/latest.json", "reports/latest.json", "summary.json")
SEARCH_DIRS = ("results", "reports")


def _newest_json(root: Path) -> Path | None:
    files = [
        p
        for d in SEARCH_DIRS
        if (root / d).is_dir()
        for p in (root / d).glob("*.json")
        if p.is_file() and p != root / TEMPORAL
    ]
    return max(files, key=lambda p: p.stat().st_mtime, default=None)


def _read(path: Path) -> dict[str, Any] | None:
    if not path.is_file() or path.stat().st_size > MAX_REPORT_BYTES:
        return None
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return report if isinstance(report, dict) else None


def latest_summary(evals_dir: Path) -> dict[str, Any]:
    root = evals_dir.resolve()
    path = next((root / p for p in PREFERRED if (root / p).is_file()), None) or _newest_json(root)
    report = _read(path) if path else None
    if path is None or report is None:
        return {"status": "not_run"}
    body: dict[str, Any] = {"status": "ok", "source": str(path.relative_to(root)), "report": report}
    temporal = _read(root / TEMPORAL)
    if temporal is not None:
        body["engine_temporal"] = temporal
    return body
