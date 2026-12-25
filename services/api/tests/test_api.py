from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import select
from too_early_engine import Engine, Settings
from too_early_engine.providers import ProviderError
from too_early_engine.router import ModelRouter, ModelSpec
from too_early_engine.store import Alert, Store

CONTRACT_KEYS = {"run_id", "status", "demo", "idea", "mode", "verdict", "attempts", "blockers",
                 "wake_conditions", "competitors", "founder_brief", "cost_panel", "trace"}
ORIGIN = "http://localhost:3000"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'api.db'}",
        force_demo=True,
        seed_dir=tmp_path / "no-seed",
        evals_dir=tmp_path / "evals",
        cors_origins=(ORIGIN,),
        rate_limit_per_min=1000,
    )


def client_for(settings: Settings, **kw: object) -> TestClient:
    return TestClient(create_app(settings, **kw))  # type: ignore[arg-type]


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with client_for(settings) as c:
        yield c


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok", "demo": True, "db": "sqlite"}


def test_analyze_returns_contract_shape_and_is_stored(client: TestClient) -> None:
    res = client.post("/v1/analyze", json={"idea": "smart glasses for navigation", "mode": "verdict", "budget_usd": 0.5})
    assert res.status_code == 200
    body = res.json()
    assert set(body) == CONTRACT_KEYS and body["demo"] is True and body["founder_brief"] is None
    assert body["attempts"][0]["source_url"].startswith("https://")
    assert body["cost_panel"]["total_cost_usd"] == 0.0
    again = client.get(f"/v1/runs/{body['run_id']}")
    assert again.status_code == 200 and again.json() == body


def test_founder_mode_returns_brief(client: TestClient) -> None:
    body = client.post("/v1/analyze", json={"idea": "electric car", "mode": "founder",
                                            "founder_profile": {"skills": ["hardware"], "budget": "low"}}).json()
    assert body["founder_brief"]["first_experiment"]["kill_criterion"]


@pytest.mark.parametrize(
    "payload",
    [{"idea": "x"}, {"idea": "smart glasses", "unknown": 1}, {"idea": "a" * 501}, {"idea": "ok idea", "budget_usd": -1},
     {"idea": "ok idea", "mode": "nope"}],
)
def test_invalid_input_is_structured(client: TestClient, payload: dict) -> None:
    res = client.post("/v1/analyze", json=payload)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_input" and res.json()["error"]["message"]


def test_unknown_run_is_not_found(client: TestClient) -> None:
    res = client.get("/v1/runs/does-not-exist")
    assert res.status_code == 404 and res.json()["error"]["code"] == "not_found"


def test_stream_emits_steps_then_result(client: TestClient) -> None:
    with client.stream("POST", "/v1/analyze/stream", json={"idea": "electric car"}) as res:
        assert res.status_code == 200 and res.headers["content-type"].startswith("text/event-stream")
        events = parse_sse(res.read().decode())
    names = [name for name, _ in events]
    assert names[-1] == "result" and names.count("result") == 1
    steps = [data["step"] for name, data in events if name == "step"]
    assert "historian" in steps and "judge" in steps
    result = events[-1][1]
    assert set(result) == CONTRACT_KEYS and [t["step"] for t in result["trace"]] == steps
    assert client.get(f"/v1/runs/{result['run_id']}").status_code == 200


def test_stream_validation_error_is_plain_json(client: TestClient) -> None:
    res = client.post("/v1/analyze/stream", json={"idea": ""})
    assert res.status_code == 422 and res.json()["error"]["code"] == "invalid_input"


def test_trends(client: TestClient) -> None:
    metrics = client.get("/v1/metrics/trends").json()["metrics"]
    assert metrics and {"metric", "value", "unit", "as_of", "source_url"} == set(metrics[0])


def test_alerts_validate_email_and_store_minimal_data(client: TestClient, settings: Settings) -> None:
    res = client.post("/v1/alerts", json={"email": "me@example.com", "idea": "smart glasses", "wake_condition": "battery < 100"})
    assert res.status_code == 201 and res.json()["status"] == "watching" and res.json()["id"]
    bad = client.post("/v1/alerts", json={"email": "not-an-email", "idea": "smart glasses", "wake_condition": "x>1"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_input"
    with Store(settings.database_url).session() as s:
        row = s.scalars(select(Alert)).one()
    assert row.email_domain == "example.com" and "me@" not in row.email_hash


def test_evals_summary_not_run_then_latest(client: TestClient, settings: Settings) -> None:
    assert client.get("/v1/evals/summary").json() == {"status": "not_run"}
    results = settings.evals_dir / "results"  # type: ignore[operator]
    results.mkdir(parents=True)
    (results / "summary.json").write_text(json.dumps({"configs": [{"name": "strong-only", "accuracy": 0.5}]}))
    body = client.get("/v1/evals/summary").json()
    assert body["status"] == "ok" and body["report"]["configs"][0]["name"] == "strong-only"


def test_rate_limit(settings: Settings) -> None:
    with client_for(replace(settings, rate_limit_per_min=2)) as c:
        codes = [c.get("/v1/metrics/trends").status_code for _ in range(3)]
        assert codes == [200, 200, 429]
        res = c.get("/v1/metrics/trends")
        assert res.json()["error"]["code"] == "rate_limited" and res.headers["retry-after"].isdigit()
        assert c.get("/health").status_code == 200  # health is not rate limited


def test_api_key_auth(settings: Settings) -> None:
    with client_for(replace(settings, require_api_key=True, api_keys=("env-key-123",))) as c:
        assert c.get("/v1/metrics/trends").status_code == 401
        assert c.get("/v1/metrics/trends", headers={"X-API-Key": "wrong"}).json()["error"]["code"] == "unauthorized"
        assert c.get("/v1/metrics/trends", headers={"X-API-Key": "env-key-123"}).status_code == 200
        db_key = Store(settings.database_url).create_api_key("bob")
        assert c.get("/v1/metrics/trends", headers={"Authorization": f"Bearer {db_key}"}).status_code == 200
        assert c.get("/health").status_code == 200


def test_security_headers_and_cors(client: TestClient) -> None:
    res = client.get("/v1/metrics/trends", headers={"Origin": ORIGIN})
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in res.headers["content-security-policy"]
    assert res.headers["cache-control"] == "no-store"
    assert res.headers["access-control-allow-origin"] == ORIGIN
    evil = client.get("/v1/metrics/trends", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in evil.headers
    preflight = client.options("/v1/analyze", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"})
    assert preflight.status_code == 200


def test_oversized_body_rejected(client: TestClient) -> None:
    res = client.post("/v1/analyze", content=b"{" + b" " * 20000 + b"}", headers={"Content-Type": "application/json"})
    assert res.status_code == 413 and res.json()["error"]["code"] == "invalid_input"


class DownProvider:
    name = "down"

    async def complete(self, **_: object) -> object:
        raise ProviderError("down", "HTTP 503", 503)


def live_engine(settings: Settings) -> Engine:
    spec = [ModelSpec("down", "m")]
    router = ModelRouter({"down": DownProvider()}, {"small": spec, "strong": spec, "critic": spec})  # type: ignore[dict-item]
    return Engine(settings, router=router)


def test_live_mode_requires_key_and_daily_budget(settings: Settings) -> None:
    live = replace(settings, force_demo=False, api_keys=("k-1",), daily_budget_usd=0.0)
    with client_for(live, engine=live_engine(live)) as c:
        assert c.post("/v1/analyze", json={"idea": "smart glasses"}).status_code == 401
        res = c.post("/v1/analyze", json={"idea": "smart glasses"}, headers={"X-API-Key": "k-1"})
        assert res.status_code == 402 and res.json()["error"]["code"] == "budget_exceeded"


def test_provider_outage_gives_partial_result_not_error(settings: Settings) -> None:
    live = replace(settings, force_demo=False, api_keys=("k-1",), daily_budget_usd=5.0)
    with client_for(live, engine=live_engine(live)) as c:
        res = c.post("/v1/analyze", json={"idea": "smart glasses"}, headers={"X-API-Key": "k-1"})
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "partial" and body["demo"] is False and body["attempts"]
        assert c.get("/health").json()["demo"] is False


def test_evals_summary_prefers_ablation_and_adds_engine_temporal(client: TestClient, settings: Settings) -> None:
    reports = settings.evals_dir / "reports"  # type: ignore[operator]
    reports.mkdir(parents=True)
    (reports / "engine_temporal.json").write_text(json.dumps({"summary": {"accuracy": 0.0}}))
    assert client.get("/v1/evals/summary").json() == {"status": "not_run"}  # temporal alone is not the ablation
    (reports / "ablation.json").write_text(json.dumps({"rows": []}))
    body = client.get("/v1/evals/summary").json()
    assert body["source"] == "reports/ablation.json" and body["report"] == {"rows": []}
    assert body["engine_temporal"] == {"summary": {"accuracy": 0.0}}


def test_api_image_ships_the_seed_corpus() -> None:
    """No Docker in CI's python job: guard statically that the image carries data/seed."""
    root = Path(__file__).resolve().parents[3]
    dockerfile = (root / "infra" / "api.Dockerfile").read_text()
    ignore = (root / "infra" / "api.Dockerfile.dockerignore").read_text()
    assert "COPY data/seed data/seed" in dockerfile and "SEED_DIR=/app/data/seed" in dockerfile
    assert "!data/seed/*.json" in ignore
