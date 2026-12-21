"""Deleting a business that has bookings no longer fails

- The foreign keys from bookings (service, resource, draft) and from
  messages (draft) are now checked at commit. Deleting a tenant cascades to
  services, drafts and bookings in no fixed order; checked at once, a service
  could go before the booking that points at it, and delete_expired_demos
  failed with ForeignKeyViolation (the scheduled drain answered 500 from
  2026-12-08). Deleting a service, resource or draft that is still used is
  still refused, only at commit instead of at the statement.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-21
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
alter table bookings alter constraint bookings_tenant_id_service_id_fkey deferrable initially deferred;
alter table bookings alter constraint bookings_tenant_id_resource_id_fkey deferrable initially deferred;
alter table bookings alter constraint bookings_tenant_id_draft_id_fkey deferrable initially deferred;
alter table messages alter constraint messages_tenant_id_draft_id_fkey deferrable initially deferred;
"""

DOWNGRADE = """
alter table messages alter constraint messages_tenant_id_draft_id_fkey not deferrable;
alter table bookings alter constraint bookings_tenant_id_draft_id_fkey not deferrable;
alter table bookings alter constraint bookings_tenant_id_resource_id_fkey not deferrable;
alter table bookings alter constraint bookings_tenant_id_service_id_fkey not deferrable;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
