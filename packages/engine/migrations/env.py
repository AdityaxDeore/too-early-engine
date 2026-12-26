"""Alembic environment: models come from too_early_engine.store, URL from DATABASE_URL."""

from __future__ import annotations

import os

from alembic import context
from too_early_engine.store import Base, make_engine

target_metadata = Base.metadata


def _url() -> str:
    url = context.config.get_main_option("sqlalchemy.url") or os.environ.get(
        "DATABASE_URL"
    )
    if not url:
        raise RuntimeError(
            "Set DATABASE_URL (or pass -x / sqlalchemy.url) before running migrations."
        )
    return url


def run_migrations_offline() -> None:
    context.configure(
        url=make_engine(_url()).url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(_url())
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata, render_as_batch=True
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
