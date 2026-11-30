"""The agent: knowledge, drafts, runs and bookings

- knowledge_documents / knowledge_chunks: the business's own text, split
  and embedded with pgvector (decisión 0008).
- drafts: what the agent proposes; at most one pending per thread, tied to
  the thread version it answers (decisión 0006).
- agent_runs: every run with its steps, tokens and outcome (the "Why?" panel).
- bookings: confirmed only by approving a draft or by hand; overlaps for the
  same resource are impossible (decisión 0011).
- messages.draft_id now points at the approved draft.
- tenants.assistant_enabled: a business can turn the assistant off.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
alter table tenants add column assistant_enabled boolean not null default true;
grant update (assistant_enabled) on tenants to inbox_app;

create table knowledge_documents (
  id              uuid not null default gen_random_uuid(),
  tenant_id       uuid not null references tenants(id) on delete cascade,
  title           text not null check (length(btrim(title)) between 1 and 120),
  content         text not null check (length(content) between 1 and 200000),
  content_sha256  bytea not null check (length(content_sha256) = 32),
  status          text not null default 'pending' check (status in ('pending', 'ready', 'failed')),
  created_at      timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, content_sha256)
);

create table knowledge_chunks (
  id           uuid not null default gen_random_uuid(),
  tenant_id    uuid not null,
  document_id  uuid not null,
  ordinal      int not null check (ordinal >= 0),
  content      text not null,
  embedding    vector(768) not null,
  primary key (tenant_id, id),
  unique (tenant_id, document_id, ordinal),
  foreign key (tenant_id, document_id) references knowledge_documents (tenant_id, id) on delete cascade
);
create index knowledge_chunks_embedding_idx on knowledge_chunks using hnsw (embedding vector_cosine_ops);

create table agent_runs (
  id                 uuid not null default gen_random_uuid(),
  tenant_id          uuid not null,
  thread_id          uuid not null,
  thread_version     int not null,
  model              text,
  prompt_tokens      int,
  completion_tokens  int,
  latency_ms         int,
  steps              jsonb not null default '[]',
  outcome            text not null check (outcome in ('draft', 'needs_human', 'error', 'quota_exhausted')),
  error              text,
  created_at         timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, thread_id) references threads (tenant_id, id) on delete cascade
);
create index agent_runs_thread_idx on agent_runs (tenant_id, thread_id, created_at desc);

create table drafts (
  id                  uuid not null default gen_random_uuid(),
  tenant_id           uuid not null,
  thread_id           uuid not null,
  thread_version      int not null,
  run_id              uuid not null,
  body                text not null check (length(btrim(body)) between 1 and 4000),
  citations           jsonb not null default '[]',
  proposed_actions    jsonb not null default '[]',
  needs_human_reason  text,
  status              text not null default 'pending'
                      check (status in ('pending', 'approved', 'edited', 'rejected', 'superseded')),
  decided_by          text,
  decided_at          timestamptz,
  created_at          timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, thread_id) references threads (tenant_id, id) on delete cascade,
  foreign key (tenant_id, run_id) references agent_runs (tenant_id, id) on delete cascade,
  check ((status in ('approved', 'edited', 'rejected')) = (decided_at is not null)),
  check ((decided_by is null) = (decided_at is null))
);
create unique index drafts_one_pending_idx on drafts (tenant_id, thread_id) where status = 'pending';
-- One live or sent draft per thread version. Rejected and superseded ones
-- stay for the record, so a new draft can follow them.
create unique index drafts_one_per_version_idx on drafts (tenant_id, thread_id, thread_version)
  where status in ('pending', 'approved', 'edited');

alter table messages
  add foreign key (tenant_id, draft_id) references drafts (tenant_id, id);
create unique index messages_one_per_draft_idx on messages (tenant_id, draft_id) where draft_id is not null;

create table bookings (
  id           uuid not null default gen_random_uuid(),
  tenant_id    uuid not null,
  service_id   uuid not null,
  resource_id  uuid not null,
  contact_id   uuid not null,
  during       tstzrange not null check (not isempty(during) and lower_inc(during) and not upper_inc(during)),
  status       text not null default 'confirmed' check (status in ('confirmed', 'cancelled')),
  draft_id     uuid,
  created_by   text not null,
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, service_id)  references services  (tenant_id, id),
  foreign key (tenant_id, resource_id) references resources (tenant_id, id),
  foreign key (tenant_id, contact_id)  references contacts  (tenant_id, id) on delete cascade,
  foreign key (tenant_id, draft_id)    references drafts    (tenant_id, id),
  unique (tenant_id, draft_id),
  exclude using gist (tenant_id with =, resource_id with =, during with &&) where (status = 'confirmed')
);
create index bookings_resource_time_idx on bookings using gist (tenant_id, resource_id, during)
  where status = 'confirmed';

alter table jobs drop constraint jobs_kind_check;
alter table jobs add constraint jobs_kind_check
  check (kind in ('send_email', 'draft_reply', 'embed_document'));

alter table knowledge_documents enable row level security;
alter table knowledge_chunks enable row level security;
alter table agent_runs enable row level security;
alter table drafts enable row level security;
alter table bookings enable row level security;

create policy knowledge_documents_all on knowledge_documents for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy knowledge_chunks_all on knowledge_chunks for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy agent_runs_all on agent_runs for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy drafts_all on drafts for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());
create policy bookings_all on bookings for all to inbox_app
  using (tenant_id = app_tenant_id()) with check (tenant_id = app_tenant_id());

grant select, insert (tenant_id, title, content, content_sha256), update (status), delete
  on knowledge_documents to inbox_app;
grant select, insert (tenant_id, document_id, ordinal, content, embedding), delete
  on knowledge_chunks to inbox_app;
grant select, insert (id, tenant_id, thread_id, thread_version, model, prompt_tokens,
  completion_tokens, latency_ms, steps, outcome, error) on agent_runs to inbox_app;
grant select, insert (tenant_id, thread_id, thread_version, run_id, body, citations,
  proposed_actions, needs_human_reason), update (status, decided_by, decided_at) on drafts to inbox_app;
grant select, insert (tenant_id, service_id, resource_id, contact_id, during, draft_id, created_by),
  update (status) on bookings to inbox_app;
"""

DOWNGRADE = """
alter table jobs drop constraint jobs_kind_check;
delete from jobs where kind <> 'send_email';
alter table jobs add constraint jobs_kind_check check (kind in ('send_email'));
drop table bookings;
drop index messages_one_per_draft_idx;
alter table messages drop constraint messages_tenant_id_draft_id_fkey;
drop table drafts;
drop table agent_runs;
drop table knowledge_chunks;
drop table knowledge_documents;
alter table tenants drop column assistant_enabled;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
