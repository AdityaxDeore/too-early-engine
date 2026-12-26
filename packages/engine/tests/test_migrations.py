"""Alembic migrations stay in lockstep with the SQLAlchemy models (offline, temp sqlite)."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from too_early_engine.store import Base, Store, make_engine

ENGINE_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def db_url(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'migrate.db'}"


def _config(url: str) -> Config:
    cfg = Config(str(ENGINE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(ENGINE_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_upgrade_creates_every_model_table(db_url: str) -> None:
    command.upgrade(_config(db_url), "head")
    engine = make_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert set(Base.metadata.tables) <= tables
    assert "alembic_version" in tables


def test_migrated_schema_has_no_drift_from_models(db_url: str) -> None:
    command.upgrade(_config(db_url), "head")
    with make_engine(db_url).connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_downgrade_to_base_drops_tables(db_url: str) -> None:
    cfg = _config(db_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    assert set(inspect(make_engine(db_url)).get_table_names()) <= {"alembic_version"}


def test_create_all_demo_path_still_works(tmp_path: Path) -> None:
    store = Store(f"sqlite:///{tmp_path / 'demo.db'}")
    store.init()
    assert set(Base.metadata.tables) <= set(inspect(store.engine).get_table_names())
