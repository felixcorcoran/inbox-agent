"""Conversations, the chat widget, the job queue and rate limits

- contacts, threads, messages: what customers write and what the team answers.
  In M3 answers are written by a person (author_user_id); from M4 they can
  also come from an approved draft (draft_id).
- widgets: the public key a business puts on its website, and the sites
  allowed to show it.
- jobs: the queue drained without a worker process (decisión 0009).
- usage_counters: fixed-window rate limits.

Tables read before the tenant is known are reached through security definer
functions with fixed behaviour, as decisión 0005 describes.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = """
create table contacts (
  id            uuid not null default gen_random_uuid(),
  tenant_id     uuid not null references tenants(id) on delete cascade,
  display_name  text not null check (length(btrim(display_name)) between 1 and 80),
  email         citext check (email is null or (length(email) <= 254 and email ~ '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$')),
  created_at    timestamptz not null default now(),
  primary key (tenant_id, id)
);

create table threads (
  id               uuid not null default gen_random_uuid(),
  tenant_id        uuid not null,
  contact_id       uuid not null,
  channel          text not null default 'widget' check (channel in ('widget')),
  status           text not null default 'open'
                   check (status in ('open', 'awaiting_approval', 'answered', 'closed')),
  token_hash       bytea not null unique check (length(token_hash) = 32),
  version          int not null default 1,
  last_message_at  timestamptz not null default now(),
  created_at       timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, contact_id) references contacts (tenant_id, id) on delete cascade
);
create index threads_inbox_idx on threads (tenant_id, last_message_at desc, id desc);
create index threads_status_idx on threads (tenant_id, status, last_message_at desc, id desc);

create table messages (
  id              uuid not null default gen_random_uuid(),
  tenant_id       uuid not null,
  thread_id       uuid not null,
  direction       text not null check (direction in ('inbound', 'outbound')),
  body            text not null check (length(btrim(body)) between 1 and 4000),
  author_user_id  text,   -- outbound written by a person
  author_name     text,
  draft_id        uuid,   -- outbound from an approved draft (M4)
  created_at      timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, thread_id) references threads (tenant_id, id) on delete cascade,
  check (
    (direction = 'inbound' and author_user_id is null and draft_id is null)
    or (direction = 'outbound' and (author_user_id is not null or draft_id is not null))
  ),
  check ((author_user_id is null) = (author_name is null))
);
create index messages_thread_idx on messages (tenant_id, thread_id, created_at, id);

create table widgets (
  public_key       text primary key check (public_key ~ '^w_[A-Za-z0-9_-]{20,}$'),
  tenant_id        uuid not null unique references tenants(id) on delete cascade,
  allowed_origins  text[] not null default '{}'
                   check (cardinality(allowed_origins) <= 10),
  active           boolean not null default true,
  created_at       timestamptz not null default now()
);

create table jobs (
  id               bigint generated always as identity primary key,
  tenant_id        uuid not null references tenants(id) on delete cascade,
  kind             text not null check (kind in ('send_email')),
  payload          jsonb not null,
  idempotency_key  text not null,
  status           text not null default 'queued'
                   check (status in ('queued', 'running', 'done', 'failed')),
  attempts         int not null default 0,
  max_attempts     int not null default 5 check (max_attempts between 1 and 20),
  run_after        timestamptz not null default now(),
  locked_until     timestamptz,
  last_error       text,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (tenant_id, kind, idempotency_key)
);
create index jobs_ready_idx on jobs (run_after) where status in ('queued', 'running');

create table usage_counters (
  scope         text not null,
  window_start  timestamptz not null,
  count         int not null default 0,
  primary key (scope, window_start)
);
"""

POLICIES = """
alter table contacts enable row level security;
alter table threads enable row level security;
alter table messages enable row level security;
alter table widgets enable row level security;
alter table jobs enable row level security;
-- usage_counters is not tenant data and is only reached through hit_rate_limit.

create policy contacts_all on contacts for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy threads_all on threads for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy messages_all on messages for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy widgets_all on widgets for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
-- The app only enqueues and reads its own tenant's jobs; claiming and
-- finishing go through the functions below.
create policy jobs_tenant on jobs for select to inbox_app using (tenant_id = app_tenant_id());
create policy jobs_enqueue on jobs for insert to inbox_app with check (tenant_id = app_tenant_id());

grant select, insert (tenant_id, display_name, email) on contacts to inbox_app;
grant select, insert (tenant_id, contact_id, channel, token_hash),
  update (status, version, last_message_at) on threads to inbox_app;
-- id is insertable: a reply's id comes from the client, so a retry saves it once.
grant select, insert (id, tenant_id, thread_id, direction, body, author_user_id, author_name, draft_id)
  on messages to inbox_app;
grant select, insert (public_key, tenant_id, allowed_origins),
  update (public_key, allowed_origins, active) on widgets to inbox_app;
grant select, insert (tenant_id, kind, payload, idempotency_key, max_attempts, run_after)
  on jobs to inbox_app;
"""

FUNCTIONS = """
-- The widget's public key names the business. Inactive widgets name nothing.
create function resolve_widget(p_public_key text)
returns table (tenant_id uuid, tenant_name text, allowed_origins text[])
language sql stable security definer set search_path = public, pg_temp
as $$
  select w.tenant_id, t.name, w.allowed_origins
  from widgets w join tenants t on t.id = w.tenant_id
  where w.public_key = p_public_key and w.active
$$;

-- A customer's thread token names one thread, and through it the business.
create function resolve_thread(p_token_hash bytea)
returns table (tenant_id uuid, thread_id uuid)
language sql stable security definer set search_path = public, pg_temp
as $$
  select th.tenant_id, th.id
  from threads th join widgets w on w.tenant_id = th.tenant_id and w.active
  where th.token_hash = p_token_hash
$$;

-- Counts one hit in a fixed window; true while the count is within the limit.
create function hit_rate_limit(p_scope text, p_window_seconds int, p_limit int)
returns boolean
language plpgsql security definer set search_path = public, pg_temp
as $$
declare
  current_window timestamptz :=
    to_timestamp(floor(extract(epoch from now()) / p_window_seconds) * p_window_seconds);
  hits int;
begin
  insert into usage_counters as u (scope, window_start, count)
    values (p_scope, current_window, 1)
    on conflict (scope, window_start) do update set count = u.count + 1
    returning u.count into hits;
  return hits <= p_limit;
end
$$;

-- Ready jobs, or running ones whose lease expired, oldest first. Concurrent
-- drains never get the same job (skip locked).
create function claim_jobs(p_limit int, p_lease_seconds int)
returns setof jobs
language sql security definer set search_path = public, pg_temp
as $$
  update jobs set status = 'running',
                  attempts = attempts + 1,
                  locked_until = now() + make_interval(secs => p_lease_seconds),
                  updated_at = now()
  where id in (
    select id from jobs
    where (status = 'queued' and run_after <= now())
       or (status = 'running' and locked_until < now())
    order by run_after, id
    limit p_limit
    for update skip locked
  )
  returning *
$$;

create function complete_job(p_id bigint)
returns void
language sql security definer set search_path = public, pg_temp
as $$
  update jobs set status = 'done', locked_until = null, last_error = null, updated_at = now()
  where id = p_id and status = 'running'
$$;

-- Back to the queue after a delay, or failed for good: after max_attempts,
-- or at once when retrying cannot help (p_permanent).
create function fail_job(p_id bigint, p_error text, p_retry_in_seconds int, p_permanent boolean)
returns void
language sql security definer set search_path = public, pg_temp
as $$
  update jobs set
    status = case when p_permanent or attempts >= max_attempts then 'failed' else 'queued' end,
    run_after = now() + make_interval(secs => p_retry_in_seconds),
    locked_until = null,
    last_error = left(p_error, 1000),
    updated_at = now()
  where id = p_id and status = 'running'
$$;

-- Old rate-limit windows are useless after a day.
create function forget_old_usage()
returns int
language sql security definer set search_path = public, pg_temp
as $$
  with gone as (delete from usage_counters where window_start < now() - interval '1 day' returning 1)
  select count(*)::int from gone
$$;
"""

GRANTS = """
revoke all on function resolve_widget(text) from public;
revoke all on function resolve_thread(bytea) from public;
revoke all on function hit_rate_limit(text, int, int) from public;
revoke all on function claim_jobs(int, int) from public;
revoke all on function complete_job(bigint) from public;
revoke all on function fail_job(bigint, text, int, boolean) from public;
revoke all on function forget_old_usage() from public;
grant execute on function resolve_widget(text), resolve_thread(bytea),
  hit_rate_limit(text, int, int), claim_jobs(int, int), complete_job(bigint),
  fail_job(bigint, text, int, boolean), forget_old_usage() to inbox_app;
"""


def upgrade() -> None:
    for block in (TABLES, POLICIES, FUNCTIONS, GRANTS):
        op.execute(block)


def downgrade() -> None:
    op.execute("""
        drop function forget_old_usage();
        drop function fail_job(bigint, text, int, boolean);
        drop function complete_job(bigint);
        drop function claim_jobs(int, int);
        drop function hit_rate_limit(text, int, int);
        drop function resolve_thread(bytea);
        drop function resolve_widget(text);
        drop table usage_counters;
        drop table jobs;
        drop table widgets;
        drop table messages;
        drop table threads;
        drop table contacts;
    """)
