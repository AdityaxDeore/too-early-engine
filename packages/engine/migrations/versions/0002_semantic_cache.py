"""persistent semantic cache

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from too_early_engine.store import Embedding

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "semantic_cache",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("namespace", sa.String(length=256), nullable=False),
        sa.Column("embedder", sa.String(length=128), nullable=False),
        sa.Column("dim", sa.Integer(), nullable=False),
        sa.Column("embedding", Embedding(None), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )
    with op.batch_alter_table("semantic_cache", schema=None) as batch_op:
        batch_op.create_index("ix_semantic_cache_scope", ["namespace", "embedder", "dim"], unique=False)
        batch_op.create_index(batch_op.f("ix_semantic_cache_expires_at"), ["expires_at"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("semantic_cache", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_semantic_cache_expires_at"))
        batch_op.drop_index("ix_semantic_cache_scope")

    op.drop_table("semantic_cache")
