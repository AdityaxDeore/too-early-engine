"""Load the committed seed corpus (attempts + trend metrics)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


def load_attempts(path: Path = SEED_DIR / "attempts.json") -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_metrics(path: Path = SEED_DIR / "metrics.json") -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))
