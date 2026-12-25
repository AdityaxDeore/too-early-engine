"""Runtime settings, read from environment only (no secrets in code)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def _flag(value: str | None, default: bool = False) -> bool:
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _csv(value: str | None) -> tuple[str, ...]:
    return tuple(part.strip() for part in (value or "").split(",") if part.strip())


def _float(value: str | None, default: float) -> float:
    try:
        return float(value) if value and value.strip() else default
    except ValueError:
        return default


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value and value.strip() else default
    except ValueError:
        return default


# Default model ids per provider/tier. Override per deployment via env.
DEFAULT_MODELS: dict[str, dict[str, str]] = {
    "anthropic": {"small": "claude-haiku-5-5", "strong": "claude-sonnet-5-5"},
    "openai": {"small": "gpt-4o-mini", "strong": "gpt-4o"},
    "gemini": {"small": "gemini-2.5-flash", "strong": "gemini-2.5-pro"},
    "nvidia": {"small": "meta/llama-3.1-8b-instruct", "strong": "meta/llama-3.1-70b-instruct"},
    "ollama": {"small": "llama3.1:8b", "strong": "llama3.1:8b"},
}


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./too_early.db"
    redis_url: str | None = None
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    nvidia_api_key: str | None = None
    ollama_base_url: str | None = None
    ollama_enabled: bool = False
    force_demo: bool = False
    seed_dir: Path | None = None
    evals_dir: Path | None = None
    price_table_json: str | None = None
    embedding_base_url: str | None = None
    embedding_model: str | None = None
    embedding_api_key: str | None = None
    embedding_dim: int = 0
    api_keys: tuple[str, ...] = ()
    require_api_key: bool = False
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    rate_limit_per_min: int = 30
    daily_budget_usd: float = 5.0
    max_request_budget_usd: float = 2.0
    models: Mapping[str, Mapping[str, str]] = field(default_factory=lambda: DEFAULT_MODELS)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        e = os.environ if env is None else env
        models = {p: dict(t) for p, t in DEFAULT_MODELS.items()}
        for provider, tiers in models.items():
            for tier in tiers:
                override = _clean(e.get(f"{provider.upper()}_{tier.upper()}_MODEL"))
                if override:
                    tiers[tier] = override
        seed = _clean(e.get("SEED_DIR"))
        evals = _clean(e.get("EVALS_DIR"))
        return cls(
            database_url=_clean(e.get("DATABASE_URL")) or "sqlite:///./too_early.db",
            redis_url=_clean(e.get("REDIS_URL")),
            anthropic_api_key=_clean(e.get("ANTHROPIC_API_KEY")),
            openai_api_key=_clean(e.get("OPENAI_API_KEY")),
            gemini_api_key=_clean(e.get("GEMINI_API_KEY")),
            nvidia_api_key=_clean(e.get("NVIDIA_API_KEY")),
            ollama_base_url=_clean(e.get("OLLAMA_BASE_URL")),
            ollama_enabled=_flag(e.get("OLLAMA_ENABLED")),
            force_demo=_flag(e.get("DEMO_MODE")),
            seed_dir=Path(seed) if seed else None,
            evals_dir=Path(evals) if evals else None,
            price_table_json=_clean(e.get("PRICE_TABLE_JSON")),
            embedding_base_url=_clean(e.get("EMBEDDING_BASE_URL")),
            embedding_model=_clean(e.get("EMBEDDING_MODEL")),
            embedding_api_key=_clean(e.get("EMBEDDING_API_KEY")),
            embedding_dim=_int(e.get("EMBEDDING_DIM"), 0),
            api_keys=_csv(e.get("API_KEYS")),
            require_api_key=_flag(e.get("REQUIRE_API_KEY")),
            cors_origins=_csv(e.get("CORS_ORIGINS")) or ("http://localhost:3000",),
            rate_limit_per_min=_int(e.get("RATE_LIMIT_PER_MIN"), 30),
            daily_budget_usd=_float(e.get("DAILY_BUDGET_USD"), 5.0),
            max_request_budget_usd=_float(e.get("MAX_REQUEST_BUDGET_USD"), 2.0),
            models=models,
        )

    @property
    def has_provider_keys(self) -> bool:
        return any(
            (
                self.anthropic_api_key,
                self.openai_api_key,
                self.gemini_api_key,
                self.nvidia_api_key,
                self.ollama_enabled and self.ollama_base_url,
            )
        )

    @property
    def demo(self) -> bool:
        return self.force_demo or not self.has_provider_keys


def repo_root() -> Path:
    """packages/engine/too_early_engine/config.py -> repo root."""
    return Path(__file__).resolve().parents[3]
