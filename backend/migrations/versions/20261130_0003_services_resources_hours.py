"""Services, resources and opening hours

What a business offers (services with a duration and an optional price), who
or what provides it (resources: a person or a chair) and when it is open
(opening hours, several intervals per day allowed, e.g. 10:00-14:00 and
17:00-20:00). All three are tenant data under row-level security.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
create table services (
  id                uuid not null default gen_random_uuid(),
  tenant_id         uuid not null references tenants(id) on delete cascade,
  name              text not null check (length(btrim(name)) between 1 and 80),
  duration_minutes  int  not null check (duration_minutes between 5 and 480 and duration_minutes % 5 = 0),
  price_cents       int  check (price_cents between 0 and 10000000),  -- null: "ask"
  active            boolean not null default true,
  created_at        timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, name)
);

create table resources (
  id          uuid not null default gen_random_uuid(),
  tenant_id   uuid not null references tenants(id) on delete cascade,
  name        text not null check (length(btrim(name)) between 1 and 80),
  active      boolean not null default true,
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, name)
);

-- Overlaps within a day are rejected by the API, which replaces the whole
-- week at once; the database guards the shape of each interval.
create table opening_hours (
  tenant_id  uuid not null references tenants(id) on delete cascade,
  weekday    smallint not null check (weekday between 1 and 7),  -- ISO: 1 = Monday
  opens      time not null,
  closes     time not null,
  primary key (tenant_id, weekday, opens),
  check (closes > opens),
  check (opens = date_trunc('minute', opens) and closes = date_trunc('minute', closes))
);

alter table services enable row level security;
alter table resources enable row level security;
alter table opening_hours enable row level security;

create policy services_all on services for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy resources_all on resources for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy opening_hours_all on opening_hours for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());

-- No deletes for services and resources: bookings will point at them, so
-- they are archived (active = false) instead.
grant select, insert (tenant_id, name, duration_minutes, price_cents, active),
  update (name, duration_minutes, price_cents, active) on services to inbox_app;
grant select, insert (tenant_id, name, active), update (name, active) on resources to inbox_app;
grant select, insert, delete on opening_hours to inbox_app;
"""

DOWNGRADE = """
drop table opening_hours;
drop table resources;
drop table services;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
