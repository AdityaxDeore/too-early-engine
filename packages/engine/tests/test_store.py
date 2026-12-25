from __future__ import annotations

from pathlib import Path

from sqlalchemy import JSON, select
from sqlalchemy.dialects import postgresql, sqlite
from too_early_engine import AnalyzeRequest, Engine, Settings
from too_early_engine.store import Alert, ApiKey, CostLedger, Embedding, Store


def make_store(tmp_path: Path) -> Store:
    store = Store(f"sqlite:///{tmp_path / 'test.db'}")
    store.init()
    return store


async def test_run_roundtrip_and_normalised_rows(tmp_path: Path, demo_settings: Settings) -> None:
    store = make_store(tmp_path)
    result = await Engine(demo_settings).analyze(AnalyzeRequest(idea="electric car"))
    store.save_run(result)
    assert store.get_run(result.run_id) == result
    assert store.get_run("missing") is None
    with store.session() as s:
        assert s.scalars(select(CostLedger)).all()
    assert store.spent_today() == 0.0
    assert store.dialect == "sqlite" and store.ping()


def test_alert_stores_hash_and_domain_only(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    store.add_alert("Founder@Example.com", "smart glasses", "battery < 100 USD/kWh")
    with store.session() as s:
        alert = s.scalars(select(Alert)).one()
    assert alert.email_domain == "example.com"
    assert "founder" not in alert.email_hash and len(alert.email_hash) == 64


def test_api_keys_are_hashed_at_rest(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    raw = store.create_api_key("alice")
    assert store.verify_api_key(raw) and not store.verify_api_key(raw + "x")
    with store.session() as s:
        row = s.scalars(select(ApiKey)).one()
    assert raw not in (row.key_hash, row.prefix) and row.key_hash != raw


def test_metrics_sync_and_cache_kv(tmp_path: Path, demo_settings: Settings) -> None:
    store = make_store(tmp_path)
    corpus = Engine(demo_settings).corpus
    store.sync_metrics(corpus.metrics)
    store.sync_metrics(corpus.metrics)  # idempotent upsert
    metrics = store.list_metrics()
    assert len(metrics) == len(corpus.metrics) and metrics[0]["value"] == 139
    store.set("k", "v", 60)
    assert store.get("k") == "v"
    store.set("old", "v", -1)
    assert store.get("old") is None
    assert [store.incr("n", 60) for _ in range(3)] == [1, 2, 3]


def test_embedding_column_uses_pgvector_only_on_postgres() -> None:
    col = Embedding(256)
    assert type(col.load_dialect_impl(postgresql.dialect())).__name__ == "VECTOR"
    assert isinstance(col.load_dialect_impl(sqlite.dialect()), JSON)
