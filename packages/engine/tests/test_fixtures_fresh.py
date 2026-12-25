"""The web's offline sample is a recorded demo-engine run; it must match the current engine and seed."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_web_fixtures_are_fresh() -> None:
    script = ROOT / "scripts" / "export_web_fixtures.py"
    proc = subprocess.run([sys.executable, str(script), "--check"], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
