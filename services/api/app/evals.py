"""Latest eval/ablation report written by the evals lane, if any."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MAX_REPORT_BYTES = 2 * 1024 * 1024
PREFERRED = ("results/summary.json", "results/latest.json", "reports/latest.json", "summary.json")
SEARCH_DIRS = ("results", "reports")


def _newest_json(root: Path) -> Path | None:
    files = [p for d in SEARCH_DIRS if (root / d).is_dir() for p in (root / d).glob("*.json") if p.is_file()]
    return max(files, key=lambda p: p.stat().st_mtime, default=None)


def latest_summary(evals_dir: Path) -> dict[str, Any]:
    root = evals_dir.resolve()
    path = next((root / p for p in PREFERRED if (root / p).is_file()), None) or _newest_json(root)
    if path is None or path.stat().st_size > MAX_REPORT_BYTES:
        return {"status": "not_run"}
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"status": "not_run"}
    return {"status": "ok", "source": str(path.relative_to(root)), "report": report}
