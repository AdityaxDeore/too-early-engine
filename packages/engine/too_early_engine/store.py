"""Persistence: SQLAlchemy models + repository. SQLite by default, Postgres via DATABASE_URL.

On Postgres the cache embedding column is a pgvector `vector`; elsewhere it is
JSON, so SQLite tests and demo mode need no extension.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
    func,
    select,
    text,
)
from sqlalchemy.engine import Dialect, Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator, TypeEngine

from .corpus import SeedMetric
from .models import AnalysisResult

EMBED_DIM = 256
KEY_PREFIX = "tee_"


def _now() -> datetime:
    return datetime.now(UTC)


def _uuid() -> str:
    return str(uuid.uuid4())


def hash_secret(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class Embedding(TypeDecorator[list[float]]):
    """pgvector on Postgres (when the package is installed), JSON everywhere else."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int | None = EMBED_DIM) -> None:
        super().__init__()
        self.dim = dim  # None = unconstrained pgvector column (any embedder dimension)

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            try:
                from pgvector.sqlalchemy import Vector

                return dialect.type_descriptor(Vector(self.dim))
            except ImportError:
                pass
        return dialect.type_descriptor(JSON())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ApiKey(Base):
    __tablename__ = "api_keys"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    prefix: Mapped[str] = mapped_column(String(12))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Idea(Base):
    __tablename__ = "ideas"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    text: Mapped[str] = mapped_column(String(500))
    mode: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Run(Base):
    """One analysis = one verdict, with the models used and the full result."""

    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    idea_id: Mapped[str] = mapped_column(ForeignKey("ideas.id"), index=True)
    status: Mapped[str] = mapped_column(String(16))
    demo: Mapped[bool] = mapped_column(Boolean)
    label: Mapped[str] = mapped_column(String(32))
    confidence: Mapped[float] = mapped_column(Float)
    models: Mapped[list[str]] = mapped_column(JSON, default=list)
    total_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    result_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AttemptRow(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    type: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[str] = mapped_column(String(16))
    source_url: Mapped[str] = mapped_column(String(2048))


class BlockerRow(Base):
    __tablename__ = "blockers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    attempt_name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16))
    detail: Mapped[str] = mapped_column(Text)
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    evidence_source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)


class MetricRow(Base):
    __tablename__ = "metrics"
    metric: Mapped[str] = mapped_column(String(200), primary_key=True)
    value: Mapped[str] = mapped_column(String(64))
    unit: Mapped[str] = mapped_column(String(32))
    as_of: Mapped[str] = mapped_column(String(10))
    source_url: Mapped[str] = mapped_column(String(2048))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class WakeConditionRow(Base):
    __tablename__ = "wake_conditions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    metric: Mapped[str] = mapped_column(String(200), index=True)
    threshold: Mapped[str] = mapped_column(String(120))
    current: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16))
    source_url: Mapped[str] = mapped_column(String(2048))


class Alert(Base):
    """Data-minimal: only a hash of the address and its domain are stored."""

    __tablename__ = "alerts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email_hash: Mapped[str] = mapped_column(String(64), index=True)
    email_domain: Mapped[str] = mapped_column(String(255))
    idea: Mapped[str] = mapped_column(String(500))
    wake_condition: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(16), default="watching")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class CostLedger(Base):
    __tablename__ = "cost_ledger"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    model: Mapped[str] = mapped_column(String(120))
    tier: Mapped[str] = mapped_column(String(16))
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)


class CacheEntry(Base):
    __tablename__ = "cache_entries"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Embedding(), nullable=True)
    expires_at: Mapped[float] = mapped_column(Float, index=True)


class SemanticCacheRow(Base):
    """One persisted semantic-cache entry, valid only for the embedder that produced its vector."""

    __tablename__ = "semantic_cache"
    __table_args__ = (Index("ix_semantic_cache_scope", "namespace", "embedder", "dim"),)
    key: Mapped[str] = mapped_column(String(64), primary_key=True)  # sha256(namespace, embedder, text)
    namespace: Mapped[str] = mapped_column(String(256))
    embedder: Mapped[str] = mapped_column(String(128))
    dim: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(Embedding(None))
    value: Mapped[str] = mapped_column(Text)  # JSON
    expires_at: Mapped[float] = mapped_column(Float, index=True)


def _normalise_url(url: str) -> str:
    # SQLAlchemy wants an explicit driver for psycopg 3.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def make_engine(database_url: str) -> Engine:
    url = _normalise_url(database_url)
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}}
    return create_engine(url, **kwargs)


class Store:
    def __init__(self, database_url: str) -> None:
        self.engine = make_engine(database_url)
        self.dialect = "postgres" if self.engine.dialect.name == "postgresql" else "sqlite"
        self._session = sessionmaker(self.engine, expire_on_commit=False)

    def init(self) -> None:
        if self.dialect == "postgres":
            with self.engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(self.engine)

    def ping(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:  # noqa: BLE001 - health check reports, never raises
            return False

    def session(self) -> Session:
        return self._session()

    # ---- runs ----------------------------------------------------------

    def save_run(self, result: AnalysisResult) -> None:
        today = _now().date()
        with self.session() as s, s.begin():
            idea = Idea(text=result.idea, mode=result.mode)
            s.add(idea)
            s.flush()
            s.add(
                Run(
                    id=result.run_id,
                    idea_id=idea.id,
                    status=result.status,
                    demo=result.demo,
                    label=result.verdict.label,
                    confidence=result.verdict.confidence,
                    models=sorted({m.name for m in result.cost_panel.models}),
                    total_cost_usd=result.cost_panel.total_cost_usd,
                    result_json=result.model_dump_json(),
                )
            )
            s.flush()
            s.add_all(
                AttemptRow(run_id=result.run_id, name=a.name, year=a.year, type=a.type, outcome=a.outcome, source_url=a.source_url)
                for a in result.attempts
            )
            s.add_all(
                BlockerRow(
                    run_id=result.run_id, attempt_name=b.attempt_name, kind=b.kind, detail=b.detail, quote=b.quote,
                    status=b.status, evidence_source_url=b.evidence.source_url if b.evidence else None,
                )
                for b in result.blockers
            )
            s.add_all(
                WakeConditionRow(run_id=result.run_id, **w.model_dump()) for w in result.wake_conditions
            )
            s.add_all(
                CostLedger(
                    run_id=result.run_id, day=today, model=m.name, tier=m.tier,
                    tokens_in=m.tokens_in, tokens_out=m.tokens_out, cost_usd=m.cost_usd,
                )
                for m in result.cost_panel.models
            )

    def get_run(self, run_id: str) -> AnalysisResult | None:
        with self.session() as s:
            row = s.get(Run, run_id)
            return AnalysisResult.model_validate_json(row.result_json) if row else None

    def spent_today(self) -> float:
        with self.session() as s:
            total = s.scalar(select(func.coalesce(func.sum(CostLedger.cost_usd), 0.0)).where(CostLedger.day == _now().date()))
            return float(total or 0.0)

    # ---- metrics -------------------------------------------------------

    def sync_metrics(self, metrics: tuple[SeedMetric, ...]) -> int:
        with self.session() as s, s.begin():
            for m in metrics:
                row = s.get(MetricRow, m.metric) or MetricRow(metric=m.metric)
                row.value, row.unit, row.as_of, row.source_url = str(m.value), m.unit, m.as_of, m.source_url
                s.add(row)
        return len(metrics)

    def list_metrics(self) -> list[dict[str, Any]]:
        with self.session() as s:
            rows = s.scalars(select(MetricRow).order_by(MetricRow.metric)).all()
            return [
                {"metric": r.metric, "value": _parse_value(r.value), "unit": r.unit, "as_of": r.as_of, "source_url": r.source_url}
                for r in rows
            ]

    # ---- alerts --------------------------------------------------------

    def add_alert(self, email: str, idea: str, wake_condition: str) -> str:
        normalised = email.strip().lower()
        with self.session() as s, s.begin():
            alert = Alert(
                email_hash=hash_secret(normalised),
                email_domain=normalised.rsplit("@", 1)[-1],
                idea=idea,
                wake_condition=wake_condition,
            )
            s.add(alert)
            s.flush()
            return alert.id

    # ---- api keys ------------------------------------------------------

    def create_api_key(self, user_name: str) -> str:
        """Create a user + key; returns the raw key once (only its hash is stored)."""
        raw = KEY_PREFIX + secrets.token_urlsafe(32)
        with self.session() as s, s.begin():
            user = User(name=user_name)
            s.add(user)
            s.flush()
            s.add(ApiKey(user_id=user.id, key_hash=hash_secret(raw), prefix=raw[:8]))
        return raw

    def verify_api_key(self, raw: str) -> bool:
        digest = hash_secret(raw)
        with self.session() as s:
            row = s.scalar(select(ApiKey).where(ApiKey.key_hash == digest, ApiKey.active.is_(True)))
            return row is not None and hmac.compare_digest(row.key_hash, digest)

    # ---- cache (KV protocol, persistent exact cache) ---------------------

    def get(self, key: str) -> str | None:
        with self.session() as s:
            row = s.get(CacheEntry, key)
            return row.value if row and row.expires_at > time.time() else None

    def set(self, key: str, value: str, ttl_s: int) -> None:
        with self.session() as s, s.begin():
            row = s.get(CacheEntry, key) or CacheEntry(key=key)
            row.value, row.expires_at = value, time.time() + ttl_s
            s.add(row)

    def incr(self, key: str, ttl_s: int) -> int:
        with self.session() as s, s.begin():
            row = s.get(CacheEntry, key)
            if row is None or row.expires_at <= time.time():
                row = row or CacheEntry(key=key)
                row.value, row.expires_at = "0", time.time() + ttl_s
            row.value = str(int(row.value) + 1)
            s.add(row)
            return int(row.value)


def _parse_value(raw: str) -> float | int | str:
    try:
        number = json.loads(raw)
    except ValueError:
        return raw
    return number if isinstance(number, (int, float)) and not isinstance(number, bool) else raw
