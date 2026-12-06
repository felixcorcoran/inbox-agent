"""The assistant answers on its own unless the business asks to review first

- tenants.review_replies: false (the default) sends each reply as soon as the
  assistant writes it; true keeps every reply as a draft for a person
  (decisión 0019).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
alter table tenants add column review_replies boolean not null default false;
grant update (review_replies) on tenants to inbox_app;
"""

DOWNGRADE = """
revoke update (review_replies) on tenants from inbox_app;
alter table tenants drop column review_replies;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
