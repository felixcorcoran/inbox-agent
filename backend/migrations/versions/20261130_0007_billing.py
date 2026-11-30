"""Billing in Stripe's test mode: the plan of each business and Stripe's events

- subscriptions: the plan (free or pro) of a business and its Stripe ids.
  Members can read it; only the functions below write it.
- stripe_events: every webhook event id, stored before it is applied, so a
  resent event changes nothing (decisión 0009).

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
create table subscriptions (
  tenant_id               uuid primary key references tenants(id) on delete cascade,
  plan                    text not null default 'free' check (plan in ('free', 'pro')),
  status                  text not null default 'none',
  stripe_customer_id      text unique,
  stripe_subscription_id  text unique,
  current_period_end      timestamptz,
  updated_at              timestamptz not null default now()
);

create table stripe_events (
  id           text primary key check (id ~ '^evt_'),
  type         text not null,
  received_at  timestamptz not null default now()
);

alter table subscriptions enable row level security;
create policy subscriptions_select on subscriptions for select to inbox_app
  using (tenant_id = app_tenant_id());
grant select on subscriptions to inbox_app;
-- stripe_events: no grants; only record_stripe_event touches it.

-- The Stripe customer of the caller's business, kept when checkout starts.
create function set_stripe_customer(p_tenant_id uuid, p_customer_id text) returns void
language plpgsql security definer set search_path = public, pg_temp
as $$
begin
  if p_tenant_id is distinct from app_tenant_id() then
    raise exception using errcode = 'P0001', message = 'not-the-tenant';
  end if;
  insert into subscriptions (tenant_id, stripe_customer_id) values (p_tenant_id, p_customer_id)
    on conflict (tenant_id) do update
      set stripe_customer_id = excluded.stripe_customer_id, updated_at = now();
end
$$;

-- True the first time an event id is seen, false for a resend.
create function record_stripe_event(p_id text, p_type text) returns boolean
language sql security definer set search_path = public, pg_temp
as $$
  with inserted as (
    insert into stripe_events (id, type) values (p_id, p_type)
    on conflict (id) do nothing returning 1
  ) select exists (select 1 from inserted)
$$;

-- Applies what Stripe says about a subscription. The business is found by the
-- tenant id Stripe carries in metadata, or by the customer id.
create function apply_subscription(
  p_tenant_id uuid, p_customer_id text, p_subscription_id text,
  p_status text, p_plan text, p_period_end timestamptz
) returns uuid
language plpgsql security definer set search_path = public, pg_temp
as $$
declare
  target uuid := p_tenant_id;
begin
  if target is null then
    select tenant_id into target from subscriptions where stripe_customer_id = p_customer_id;
  end if;
  if target is null or not exists (select 1 from tenants where id = target and not is_demo) then
    return null;  -- not ours, or a deleted business: nothing to do
  end if;
  insert into subscriptions (tenant_id, plan, status, stripe_customer_id,
                             stripe_subscription_id, current_period_end)
    values (target, p_plan, p_status, p_customer_id, p_subscription_id, p_period_end)
    on conflict (tenant_id) do update set
      plan = excluded.plan,
      status = excluded.status,
      stripe_customer_id = coalesce(excluded.stripe_customer_id, subscriptions.stripe_customer_id),
      stripe_subscription_id = excluded.stripe_subscription_id,
      current_period_end = excluded.current_period_end,
      updated_at = now();
  return target;
end
$$;

revoke all on function set_stripe_customer(uuid, text) from public;
revoke all on function record_stripe_event(text, text) from public;
revoke all on function apply_subscription(uuid, text, text, text, text, timestamptz) from public;
grant execute on function set_stripe_customer(uuid, text), record_stripe_event(text, text),
  apply_subscription(uuid, text, text, text, text, timestamptz) to inbox_app;
"""

DOWNGRADE = """
drop function apply_subscription(uuid, text, text, text, text, timestamptz);
drop function record_stripe_event(text, text);
drop function set_stripe_customer(uuid, text);
drop table stripe_events;
drop table subscriptions;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
