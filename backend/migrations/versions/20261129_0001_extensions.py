"""Extensions the schema relies on

pgvector for embeddings, btree_gist for the bookings exclusion constraint,
citext for case-insensitive emails. All three are available on Neon.

Revision ID: 0001
Revises:
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EXTENSIONS = ("vector", "btree_gist", "citext")


def upgrade() -> None:
    for name in EXTENSIONS:
        op.execute(f'create extension if not exists "{name}"')


def downgrade() -> None:
    for name in reversed(EXTENSIONS):
        op.execute(f'drop extension if exists "{name}"')
