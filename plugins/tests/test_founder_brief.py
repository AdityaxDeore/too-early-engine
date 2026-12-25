from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from founder_brief import BriefError, main, render_brief

FIXTURE = Path(__file__).parent / "fixtures" / "analysis_founder.json"


@pytest.fixture
def result() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_brief_has_core_sections(result: dict[str, Any]) -> None:
    md = render_brief(result)
    assert md.startswith("# Founder brief: SYNTHETIC TEST FIXTURE: solar backpack charger")
    for heading in ("## Verdict", "## Founder plan", "## Why it failed", "## Earlier attempts",
                    "## Competitors", "## Wake-up conditions"):
        assert heading in md
    assert "Almost: some blockers are close to clearing" in md
    assert "confidence 62%" in md
    assert "**Strongest case against:** Fixture counterargument" in md


def test_founder_plan_fields(result: dict[str, Any]) -> None:
    md = render_brief(result)
    assert "**Twist from a cleared blocker:** Fixture twist" in md
    assert "- Test: Fixture landing page" in md
    assert "- Ask: Fixture hikers" in md
    assert "- Stop if: Under fixture threshold signups" in md
    assert "3. Third" in md and "Fourth is cut" not in md


def test_unsourced_claims_are_dropped(result: dict[str, Any]) -> None:
    md = render_brief(result)
    assert "Unsourced Attempt" not in md
    assert "Unsourced Rival" not in md
    assert "[Attempt A record](https://example.com/attempt-a)" in md
    assert "[evidence](https://example.com/metric-cost)" in md


def test_attempts_sorted_by_year(result: dict[str, Any]) -> None:
    md = render_brief(result)
    assert md.index("Fixture Attempt A") < md.index("Fixture Attempt B")


def test_quotes_only_when_present_and_pipe_escaped(result: dict[str, Any]) -> None:
    md = render_brief(result)
    assert 'Quote: "panels \\| cost too much"' in md
    demand_line = next(line for line in md.splitlines() if line.startswith("- **demand**"))
    assert "Quote" not in demand_line and "Today:" not in demand_line


def test_demo_label_and_partial(result: dict[str, Any]) -> None:
    assert "**Demo result.**" in render_brief(result)
    live = copy.deepcopy(result) | {"demo": False, "status": "partial"}
    md = render_brief(live)
    assert "Demo result" not in md
    assert "**Partial result.**" in md


def test_verdict_mode_has_no_founder_plan(result: dict[str, Any]) -> None:
    md = render_brief(result | {"founder_brief": None, "mode": "verdict"})
    assert "Not available: run the engine in founder mode." in md


def test_rejects_non_analysis_input() -> None:
    with pytest.raises(BriefError):
        render_brief({"foo": 1})
    with pytest.raises(BriefError):
        render_brief({"idea": "x", "attempts": "not a list"})


def test_cli_writes_file(tmp_path: Path) -> None:
    out = tmp_path / "brief.md"
    assert main([str(FIXTURE), "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("# Founder brief:")


def test_cli_bad_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert main([str(bad)]) == 1
    assert "error:" in capsys.readouterr().err
