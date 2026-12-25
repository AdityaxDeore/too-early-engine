import json
from pathlib import Path

import httpx
import pytest

from data.ingest import openalex, patentsview, postmortems
from data.ingest.blockers import classify_reason
from data.ingest.http import SafeJsonClient
from data.ingest.schema import validate_attempt

WORK = {
    "id": "https://openalex.org/W1",
    "doi": "https://doi.org/10.1000/xyz",
    "display_name": "Head-mounted displays for navigation",
    "publication_year": 2001,
    "abstract_inverted_index": {"Displays": [0], "worn": [1], "on": [2], "head.": [3]},
    "topics": [{"display_name": "Augmented Reality"}],
}


def _mock(host: str, payload: dict, tmp_path: Path, seen: list) -> SafeJsonClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=payload)

    return SafeJsonClient(host, cache_dir=tmp_path, transport=httpx.MockTransport(handler))


def test_openalex_normalise_work() -> None:
    row = openalex.normalise_work(WORK)
    assert row is not None and validate_attempt(row) == []
    assert row["summary"] == "Displays worn on head."
    assert row["source_url"] == "https://doi.org/10.1000/xyz"
    assert row["idea_tags"] == ["augmented reality"] and row["blockers"] == []


def test_openalex_falls_back_to_openalex_id_and_drops_unsourced() -> None:
    assert openalex.normalise_work({**WORK, "doi": None})["source_url"] == "https://openalex.org/W1"
    assert openalex.normalise_work({**WORK, "doi": None, "id": None}) is None
    assert openalex.normalise_work({**WORK, "publication_year": None}) is None


def test_openalex_search_sends_filter_and_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENALEX_API_KEY", "k1")
    monkeypatch.setenv("OPENALEX_MAILTO", "ops@example.org")
    seen: list = []
    client = _mock("api.openalex.org", {"results": [WORK, {"id": None}]}, tmp_path, seen)
    rows = openalex.search_works("smart glasses", before_year=2010, limit=500, client=client)
    assert len(rows) == 1
    params = seen[0].url.params
    assert params["filter"] == "publication_year:<2010" and params["per-page"] == "50"
    assert params["api_key"] == "k1" and params["mailto"] == "ops@example.org"


def test_patentsview_skips_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    assert patentsview.search_patents("glasses") == {
        "status": "skipped", "reason": "USPTO_API_KEY not set", "attempts": [],
    }


def test_patentsview_normalise_and_search(tmp_path: Path) -> None:
    patent = {
        "patent_id": "8203502", "patent_title": "Wearable heads-up display",
        "patent_date": "2012-06-19", "patent_abstract": "A display worn on the head.",
        "assignees": [{"assignee_organization": "Example Corp"}],
    }
    seen: list = []
    client = _mock("search.patentsview.org", {"patents": [patent, {"patent_id": "../x"}]}, tmp_path, seen)
    result = patentsview.search_patents("heads-up display", before_year=2015, client=client)
    assert result["status"] == "ok" and len(result["attempts"]) == 1
    row = result["attempts"][0]
    assert validate_attempt(row) == []
    assert row["year"] == 2012 and row["source_url"] == "https://patents.google.com/patent/US8203502"
    assert "Example Corp" in row["summary"]
    query = json.loads(seen[0].url.params["q"])
    assert query["_and"][1] == {"_lt": {"patent_date": "2015-01-01"}}


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Ran out of cash", "cost"),
        ("Battery life too short", "battery"),
        ("Regulatory approval blocked launch", "law"),
        ("No market need", "demand"),
        ("Outcompeted by incumbents", "distribution"),
        ("Hardware was unreliable", "tech"),
        ("Founder disagreement", "other"),
    ],
)
def test_classify_reason(text: str, kind: str) -> None:
    assert classify_reason(text) == kind


def test_postmortem_csv_and_json(tmp_path: Path) -> None:
    csv_path = tmp_path / "reg.csv"
    csv_path.write_text(
        "name,year,outcome,reasons,source_url,tags\n"
        "TestCo,2015,failed,Ran out of cash; No market need,https://example.org/testco,iot;home\n"
        "NoSource,2016,failed,cash,,\n"
        "BadYear,soon,failed,cash,https://example.org/b,\n",
        encoding="utf-8",
    )
    kept, dropped = postmortems.load_registry(csv_path)
    assert dropped == 2 and len(kept) == 1
    row = kept[0]
    assert [b["kind"] for b in row["blockers"]] == ["cost", "demand"]
    assert all(b["quote"] is None for b in row["blockers"])
    assert row["idea_tags"] == ["iot", "home"] and validate_attempt(row) == []

    json_path = tmp_path / "reg.json"
    json_path.write_text(json.dumps([{"name": "J", "year": 2010, "outcome": "weird",
                                      "reasons": ["too expensive"], "source_url": "https://example.org/j"}]))
    kept, dropped = postmortems.load_registry(json_path)
    assert dropped == 0 and kept[0]["outcome"] == "unknown"


def test_postmortem_rejects_unknown_format(tmp_path: Path) -> None:
    path = tmp_path / "reg.txt"
    path.write_text("x")
    with pytest.raises(ValueError):
        postmortems.load_registry(path)
