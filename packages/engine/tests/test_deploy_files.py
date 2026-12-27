"""Static guards for the compose/Docker DB wiring (Docker itself is not available offline)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text()


def test_image_ships_migrations_and_ignore_file_allows_them() -> None:
    dockerfile = _read("infra/api.Dockerfile")
    ignore = _read("infra/api.Dockerfile.dockerignore")
    for path in ("packages/engine/alembic.ini", "packages/engine/migrations"):
        assert f"COPY {path} {path}" in dockerfile
    assert "!packages/engine/alembic.ini" in ignore
    assert "!packages/engine/migrations/**" in ignore


def test_compose_migrates_before_api_and_keeps_postgres_loopback_only() -> None:
    compose = _read("docker-compose.yml")
    assert 'command: ["alembic", "upgrade", "head"]' in compose
    assert "migrate:\n        condition: service_completed_successfully" in compose
    assert '"127.0.0.1:${POSTGRES_PORT:-5432}:5432"' in compose


def test_env_example_documents_postgres_vars() -> None:
    env = _read(".env.example")
    assert "POSTGRES_PASSWORD=" in env and "POSTGRES_PORT=5432" in env
