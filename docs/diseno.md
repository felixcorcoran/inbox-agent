# Diseño

Estado: borrador, 29/11/2026. Las decisiones se recogen en los [registros de decisiones](decisiones/README.md); este documento describe el sistema que sale de ellas.

## 1. El problema

Un negocio pequeño (de una a cinco personas: una peluquería, un estudio de uñas, una empresa de reformas) responde todo el día a las mismas preguntas: precios, horario, «¿tenéis algo el jueves por la tarde?». Contesta tarde porque está trabajando, y el cliente se va a otro sitio.

Un chatbot que responde solo no les sirve: un precio equivocado o dos citas a la misma hora cuestan más que una respuesta lenta. Quieren rapidez **y** control.

**Quién lo usa**

- **Cliente**: pregunta algo o quiere cita, desde la web del negocio.
- **Dueño o equipo**: ve cada conversación y lo que respondió el asistente; atiende, desde el móvil, las que el asistente le deja (dudas, datos que no salen del negocio, cambios de cita). Si prefiere revisarlo todo, aprueba, edita o rechaza cada respuesta antes de que salga.
- **Quien prueba la demo** (una persona de selección, un posible cliente): hace los dos papeles en un negocio de prueba.

## 2. Alcance

**Versión 1**

- Chat para la web de cada negocio (una etiqueta `<script>`), con lista de dominios permitidos.
- Bandeja: conversaciones, lo que respondió el asistente y, si hay uno pendiente, el borrador con sus citas a las fuentes y las acciones que propone. Aprobar, editar y aprobar, rechazar, regenerar.
- Datos del negocio: servicios (duración, precio), recursos (personas o puestos), horario y conocimiento (texto pegado o archivos Markdown).
- Agente con cuatro herramientas de solo lectura: buscar en el conocimiento, ver los servicios, consultar disponibilidad y proponer una cita.
- Respuesta automática por defecto, con «Revisar antes de enviar» como ajuste por negocio ([decisión 0019](decisiones/0019-el-asistente-responde-solo-con-limites-en-codigo.md)).
- Citas que solo se crean al aprobar (lo hace el asistente cuando el cliente elige hora, o una persona), con solapes imposibles por la propia base de datos.
- Varios negocios en la misma aplicación (multi-tenant), con roles (`owner`, `staff`) e invitaciones por email.
- `/demo` pública, con un negocio de prueba para cada visitante.
- Flujo de pago con Stripe en modo de prueba (plan gratuito y plan «pro»; el «pro» solo sube los límites).

**Fuera de la versión 1**

- Entrada por email, WhatsApp o Instagram.
- Que el asistente envíe una respuesta que no pasa las comprobaciones, o reserve una segunda cita en la misma conversación: eso siempre espera a una persona.
- Que el agente anule o cambie citas (lo hace el equipo desde la bandeja).
- App móvil nativa (la web se adapta al móvil y se puede instalar).

## 3. Arquitectura

```mermaid
flowchart LR
  subgraph Navegador
    W[Chat en la web<br/>del negocio]
    D[Panel<br/>Next.js / React]
  end

  subgraph Vercel["Un proyecto de Vercel (Hobby)"]
    N[Next.js<br/>interfaz, Better Auth, JWKS]
    F[FastAPI<br/>funciones Python<br/>/api/v1/*]
  end

  subgraph Externos["Planes gratuitos, sin tarjeta"]
    PG[(Neon Postgres<br/>pgvector, RLS)]
    G[API de Gemini]
    R[Resend]
    S[Stripe en modo prueba]
  end

  GH[GitHub Actions<br/>programado: cola, evaluaciones]

  W -- clave pública + token de conversación --> F
  D -- sesión --> N
  D -- JWT --> F
  N -- tablas de acceso --> PG
  F -- JWKS --> N
  F --> PG
  F --> G
  F --> R
  S -- webhook --> F
  GH -- token interno --> F
```

- **Next.js** se ocupa de la interfaz y del inicio de sesión. No toca las tablas del dominio ([decisión 0003](decisiones/0003-fastapi-es-el-dueno-de-los-datos.md)).
- **FastAPI** se ocupa del dominio, del esquema de la base de datos y del agente. Su documento OpenAPI es el contrato: el cliente TypeScript (`lib/api/`) se genera a partir de él con `npm run api:types` y CI falla si no coinciden.
- Los dos van en **un solo proyecto de Vercel**: Next.js en la raíz y FastAPI como funciones Python detrás de una reescritura de rutas ([decisión 0001](decisiones/0001-nextjs-y-fastapi-en-un-proyecto-de-vercel.md)).
- **Ningún servidor encendido todo el tiempo.** El trabajo en segundo plano es una cola en Postgres que se vacía después de cada petición y con una GitHub Action programada ([decisión 0009](decisiones/0009-postgres-como-cola-de-trabajos.md)).

### Estructura del código

```
/                    App de Next.js (app/[lang]/ en español e inglés, components/, lib/)
/api/index.py        Entrada de Vercel: importa la app de FastAPI de backend/
/backend/            Paquete Python
  inbox_api/
    domain/          entidades y reglas (disponibilidad, citas), sin E/S
    agent/           bucle, herramientas, prompts, puerto del modelo + adaptador de Gemini
    adapters/        base de datos (SQLAlchemy Core), email, Stripe, embeddings
    http/            routers de FastAPI, esquemas, acceso, límites
    jobs/            reclamar y completar trabajos, manejadores
  migrations/        Alembic
  tests/             unitarias, de integración (Postgres real), evaluaciones
/lib/api            Cliente TypeScript generado del OpenAPI (openapi-typescript)
/e2e                 Playwright
/docs                diseño y decisiones
```

## 4. Flujos principales

### 4.1 Escribe un cliente

```mermaid
sequenceDiagram
  participant C as Cliente (chat)
  participant F as FastAPI
  participant DB as Postgres
  participant G as Gemini
  participant O as Dueño (panel)

  C->>F: POST /widget/{key}/threads {name, body}
  F->>DB: contacto, conversación, mensaje y trabajo draft_reply en una transacción
  F-->>C: 202 {thread_id, thread_token}
  Note over F: después de responder: procesar este trabajo
  F->>DB: reclamar trabajo (SKIP LOCKED), fijar app.tenant_id
  F->>G: bucle del agente (las herramientas leen la base de datos)
  F->>DB: borrador + agent_run
  alt el negocio no revisa y el borrador pasa las comprobaciones
    F->>DB: misma transacción: approve como «assistant» (hueco, cita, mensaje de salida)
  else revisa, o hay algo que mirar
    F->>DB: thread.status = awaiting_approval
    O->>F: GET /threads/{id}/events (SSE)
    F-->>O: draft.created
    O->>F: POST /drafts/{id}/approve (Idempotency-Key)
    F->>DB: una transacción: volver a comprobar el hueco, cita, mensaje de salida, borrador aprobado, auditoría
  end
  C->>F: GET /widget/threads/{id}?after=… (sondeo: cada 1,5 s mientras espera una respuesta automática)
  F-->>C: respuesta enviada
```

- Si el trabajo de después de la respuesta no llega a ejecutarse (la función se corta, se pasa de tiempo), se queda en `queued` y lo recoge la siguiente pasada: la próxima petición a la API de ese negocio, abrir el panel o la GitHub Action programada (cada 10 minutos). El cliente ve «Recibido, el equipo te responde enseguida», que es verdad en cualquier caso.
- Si el cliente dejó su email y el negocio no es de prueba, la respuesta enviada también le llega por email (Resend). Los negocios de prueba no envían nunca emails ([decisión 0012](decisiones/0012-demo-con-negocios-de-prueba-y-limites.md)).

### 4.2 Aprobar un borrador con cita

La aprobación es el único sitio que cambia algo, así que es el camino más protegido. La usa el asistente al enviar su propia respuesta (como `assistant`, justo después de escribirla) y una persona desde la bandeja:

1. Pide la cabecera `Idempotency-Key`; si llega repetida, devuelve el primer resultado.
2. Pide `expected_version` en el cuerpo. Si la conversación tiene un mensaje nuevo del cliente, el borrador pasa a `superseded` y la API responde 409 con el estado nuevo.
3. En una sola transacción: bloquea el borrador, vuelve a comprobar el hueco e inserta la cita (la restricción de exclusión es la última defensa: si hay choque, responde 409 «hueco ocupado» y el borrador sigue pendiente). Después inserta el mensaje de salida, marca el borrador como `approved` o `edited` y escribe un evento de auditoría.
4. El email al cliente sale por la cola de trabajos (outbox), así que un fallo de Resend nunca deshace una cita ya confirmada.

### 4.3 Conocimiento

El dueño pega texto o sube Markdown (hasta 200 KB por documento). La API lo guarda, descarta duplicados por SHA-256 y encola `embed_document`. El trabajo lo parte en fragmentos (unos 800 caracteres, por títulos y párrafos, con 100 de solape), calcula sus embeddings y sustituye los fragmentos del documento en una transacción.

### 4.4 Regenerar

`POST /threads/{id}/drafts:regenerate` ejecuta el agente dentro de la petición y lo envía en directo por SSE (`token`, `tool_call`, `draft`), así que el dueño ve la respuesta escribiéndose. El borrador pendiente anterior pasa a `superseded`.

## 5. Agente

- **Bucle**: código propio, sin framework ([decisión 0007](decisiones/0007-herramientas-sin-framework-de-agentes.md)). Como mucho 4 rondas de herramientas y 30 s; después se para y deja una nota de «necesita a una persona».
- **Herramientas** (todas de solo lectura y todas limitadas al negocio del trabajo, nunca a lo que escriba el modelo):
  - `search_knowledge(query)`: los 5 fragmentos más cercanos, con su id.
  - `list_services()`.
  - `check_availability(service_id, from, to)`: huecos libres calculados en código.
  - `propose_booking(service_id, resource_id?, start)`: comprueba el hueco y devuelve una propuesta. **No reserva.**
- **Salida** (estructurada y validada con Pydantic):

  ```json
  {
    "reply": "…",
    "citations": [{"chunk_id": "…", "quote": "…"}],
    "proposed_actions": [{"type": "create_booking", "service_id": "…", "resource_id": "…", "start": "…"}],
    "needs_human": false,
    "needs_human_reason": null
  }
  ```

- **Comprobaciones en el servidor**: cada fragmento citado tiene que estar entre los recuperados en esa ejecución. Cada precio u hora de la respuesta tiene que salir de una herramienta o de un fragmento citado (se comprueba contra los resultados, no se da por bueno). Las acciones propuestas se vuelven a validar. Si una comprobación falla, el borrador no se tira: se marca `needs_human` con el motivo, para que el dueño vea por qué.
- **Inyección de instrucciones**: lo que escribe el cliente no es de fiar. El modelo no puede llegar a otros negocios (las herramientas se limitan en código), no puede cambiar nada (las herramientas son de lectura) y no puede enviar nada (aprueba una persona). Lo peor que puede pasar es un mal borrador que alguien rechaza.
- **Transparencia**: cada borrador tiene un panel «¿Por qué?» sacado de `agent_runs`: herramientas usadas con sus argumentos y resultados, citas, tokens y tiempo.

## 6. Modelo de datos

Cada tabla de un negocio lleva `tenant_id`, seguridad a nivel de fila y claves foráneas compuestas `(tenant_id, id)`, para que una fila no pueda apuntar nunca a la de otro negocio, ni siquiera por un error ([decisión 0005](decisiones/0005-varios-negocios-con-rls-y-claves-compuestas.md)).

```sql
create extension if not exists vector;
create extension if not exists btree_gist;
create extension if not exists citext;

create table tenants (
  id          uuid primary key default gen_random_uuid(),
  slug        text not null unique check (slug ~ '^[a-z0-9-]{3,40}$'),
  name        text not null check (length(name) between 1 and 120),
  timezone    text not null default 'Europe/Madrid',
  is_demo     boolean not null default false,
  expires_at  timestamptz,                       -- solo negocios de prueba
  created_at  timestamptz not null default now(),
  check (is_demo or expires_at is null)
);

create table memberships (
  tenant_id   uuid not null references tenants(id) on delete cascade,
  user_id     text not null,                     -- id de usuario de Better Auth
  role        text not null check (role in ('owner', 'staff')),
  created_at  timestamptz not null default now(),
  primary key (tenant_id, user_id)
);
create index memberships_user_idx on memberships (user_id);

create table services (
  id                uuid not null default gen_random_uuid(),
  tenant_id         uuid not null references tenants(id) on delete cascade,
  name              text not null,
  duration_minutes  int  not null check (duration_minutes between 5 and 480),
  price_cents       int  check (price_cents >= 0),  -- null: «consultar»
  active            boolean not null default true,
  primary key (tenant_id, id),
  unique (tenant_id, name)
);

create table resources (                         -- una persona o un puesto
  id         uuid not null default gen_random_uuid(),
  tenant_id  uuid not null references tenants(id) on delete cascade,
  name       text not null,
  active     boolean not null default true,
  primary key (tenant_id, id),
  unique (tenant_id, name)
);

create table opening_hours (
  tenant_id  uuid not null references tenants(id) on delete cascade,
  weekday    smallint not null check (weekday between 1 and 7),  -- ISO
  opens      time not null,
  closes     time not null check (closes > opens),
  primary key (tenant_id, weekday, opens)
);

create table contacts (
  id            uuid not null default gen_random_uuid(),
  tenant_id     uuid not null references tenants(id) on delete cascade,
  display_name  text not null check (length(display_name) between 1 and 80),
  email         citext,
  created_at    timestamptz not null default now(),
  primary key (tenant_id, id)
);

create table threads (
  id               uuid not null default gen_random_uuid(),
  tenant_id        uuid not null,
  contact_id       uuid not null,
  channel          text not null check (channel in ('widget')),
  status           text not null check (status in ('open', 'awaiting_approval', 'answered', 'closed')),
  token_hash       bytea not null,                 -- token de la conversación en el chat, en hash
  version          int not null default 1,         -- sube con cada mensaje del cliente
  last_message_at  timestamptz not null default now(),
  created_at       timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, contact_id) references contacts (tenant_id, id) on delete cascade
);
create index threads_inbox_idx on threads (tenant_id, status, last_message_at desc, id);

create table messages (
  id          uuid not null default gen_random_uuid(),
  tenant_id   uuid not null,
  thread_id   uuid not null,
  direction   text not null check (direction in ('inbound', 'outbound')),
  body        text not null check (length(body) between 1 and 4000),
  draft_id    uuid,                                -- salida: de qué borrador viene
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, thread_id) references threads (tenant_id, id) on delete cascade,
  check ((direction = 'outbound') = (draft_id is not null))
);
create index messages_thread_idx on messages (tenant_id, thread_id, created_at, id);

create table knowledge_documents (
  id              uuid not null default gen_random_uuid(),
  tenant_id       uuid not null references tenants(id) on delete cascade,
  title           text not null,
  content         text not null check (length(content) <= 200000),
  content_sha256  bytea not null,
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

create table drafts (
  id                  uuid not null default gen_random_uuid(),
  tenant_id           uuid not null,
  thread_id           uuid not null,
  thread_version      int not null,               -- versión a la que responde
  body                text not null,
  citations           jsonb not null default '[]',
  proposed_actions    jsonb not null default '[]',
  needs_human_reason  text,
  status              text not null check (status in ('pending', 'approved', 'edited', 'rejected', 'superseded')),
  decided_by          text,
  decided_at          timestamptz,
  created_at          timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, thread_id) references threads (tenant_id, id) on delete cascade,
  check ((status in ('approved', 'edited', 'rejected')) = (decided_at is not null))
);
create unique index drafts_one_pending_idx on drafts (tenant_id, thread_id) where status = 'pending';

create table bookings (
  id           uuid not null default gen_random_uuid(),
  tenant_id    uuid not null,
  service_id   uuid not null,
  resource_id  uuid not null,
  contact_id   uuid not null,
  during       tstzrange not null check (not isempty(during) and lower_inc(during) and not upper_inc(during)),
  status       text not null check (status in ('confirmed', 'cancelled')),
  draft_id     uuid,                               -- aprobación que la creó
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, service_id)  references services  (tenant_id, id),
  foreign key (tenant_id, resource_id) references resources (tenant_id, id),
  foreign key (tenant_id, contact_id)  references contacts  (tenant_id, id),
  unique (tenant_id, draft_id),
  exclude using gist (tenant_id with =, resource_id with =, during with &&) where (status = 'confirmed')
);

create table agent_runs (
  id                 uuid not null default gen_random_uuid(),
  tenant_id          uuid not null references tenants(id) on delete cascade,
  thread_id          uuid not null,
  draft_id           uuid,
  model              text not null,
  prompt_tokens      int,
  completion_tokens  int,
  latency_ms         int,
  steps              jsonb not null default '[]',  -- herramientas usadas con argumentos y resultados
  outcome            text not null check (outcome in ('draft', 'needs_human', 'error', 'quota_exhausted')),
  error              text,
  created_at         timestamptz not null default now(),
  primary key (tenant_id, id)
);

create table jobs (
  id               bigint generated always as identity primary key,
  tenant_id        uuid not null references tenants(id) on delete cascade,
  kind             text not null check (kind in ('draft_reply', 'embed_document', 'send_email')),
  payload          jsonb not null,
  idempotency_key  text not null,
  status           text not null default 'queued' check (status in ('queued', 'running', 'done', 'failed')),
  attempts         int not null default 0,
  max_attempts     int not null default 3,
  run_after        timestamptz not null default now(),
  locked_until     timestamptz,
  last_error       text,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (tenant_id, kind, idempotency_key)
);
create index jobs_ready_idx on jobs (run_after) where status in ('queued', 'running');

create table widgets (
  public_key       text primary key,              -- aleatoria, se puede publicar
  tenant_id        uuid not null references tenants(id) on delete cascade,
  allowed_origins  text[] not null,
  active           boolean not null default true
);

create table subscriptions (
  tenant_id               uuid primary key references tenants(id) on delete cascade,
  plan                    text not null default 'free' check (plan in ('free', 'pro')),
  status                  text not null default 'none',
  stripe_customer_id      text unique,
  stripe_subscription_id  text unique,
  current_period_end      timestamptz,
  updated_at              timestamptz not null default now()
);

create table stripe_events (                      -- idempotencia de los webhooks
  id            text primary key,                 -- id del evento de Stripe
  type          text not null,
  received_at   timestamptz not null default now()   -- se apunta y se aplica en la misma transacción
);

create table usage_counters (                     -- límites por ventana fija
  scope         text not null,                    -- 'global', 'tenant:<id>', 'ip:<hmac>'
  window_start  timestamptz not null,
  count         int not null default 0,
  primary key (scope, window_start)
);

create table audit_events (
  id          bigint generated always as identity primary key,
  tenant_id   uuid not null references tenants(id) on delete cascade,
  actor       text not null,                       -- id de usuario, 'agent', 'system'
  action      text not null,
  subject_id  uuid,
  data        jsonb not null default '{}',
  created_at  timestamptz not null default now()
);
create index audit_events_tenant_idx on audit_events (tenant_id, created_at desc);
```

Notas:

- El dinero va en céntimos enteros y las horas en `timestamptz`; la zona horaria del negocio solo se usa para calcular el horario y escribir las respuestas.
- `jobs`, `widgets`, `usage_counters` y `stripe_events` se leen antes de saber de qué negocio se trata, así que se llega a ellas con funciones `security definer` pequeñas (`claim_jobs`, `resolve_widget`, `hit_rate_limit`) en vez de abrírselas al rol de la aplicación ([decisión 0005](decisiones/0005-varios-negocios-con-rls-y-claves-compuestas.md)).
- HNSW con filtro por negocio filtra después de buscar. Con unos cientos de fragmentos por negocio no es un problema, y las búsquedas iterativas de pgvector cubren el caso de que el filtro descarte demasiados. Se revisa si algún negocio pasa de unos 50.000 fragmentos.
- Conservación: los negocios de prueba se borran 24 h después de crearse; las conversaciones cerradas de los negocios reales, a los 12 meses (configurable).
- Probado en Postgres 16 con pgvector: el esquema se crea entero, una cita que se solapa con otra la rechaza la base de datos y una que empieza justo cuando acaba la anterior entra.

## 7. API (FastAPI, `/api/v1`)

| Método y ruta | Quién | Notas |
|---|---|---|
| `POST /widget/{public_key}/threads` | público | El origen tiene que estar permitido; límites por IP y por negocio; devuelve `thread_token` una sola vez |
| `POST /widget/threads/{id}/messages` | token de conversación | Sube `threads.version`, deja el borrador pendiente como `superseded` y encola `draft_reply` |
| `GET /widget/threads/{id}?after=` | token de conversación | Solo los mensajes del cliente y las respuestas aprobadas |
| `GET /threads?status=&cursor=` | miembro | Paginación por clave sobre `(last_message_at, id)`, hasta 50 |
| `GET /threads/{id}` | miembro | Mensajes, borrador pendiente, citas y acciones propuestas |
| `GET /threads/{id}/events` | miembro | SSE; ver [decisión 0010](decisiones/0010-tiempo-real-con-sse-y-sondeo.md) |
| `POST /threads/{id}/drafts:regenerate` | miembro | Ejecución del agente en directo por SSE |
| `POST /drafts/{id}/approve` | miembro | `Idempotency-Key`, `{body?, expected_version}` |
| `POST /drafts/{id}/reject` | miembro | `{reason}` |
| `GET /agent-runs/{id}` | miembro | Panel «¿Por qué?» |
| `GET /availability?service_id=&from=&days=` | miembro | `from` es un día en la zona del negocio; como mucho 14 días por llamada ([decisión 0015](decisiones/0015-disponibilidad-en-hora-local-cuentas-en-utc.md)) |
| `GET/POST/PATCH /services`, `/resources`, `/opening-hours` | dueño | |
| `GET/POST/DELETE /knowledge/documents` | dueño | |
| `POST /members:invite`, `DELETE /members/{user_id}` | dueño | No se puede quitar al último dueño |
| `GET /billing` | miembro | Plan, estado y si se puede pagar |
| `POST /billing:checkout`, `POST /billing:portal` | dueño | Stripe en modo de prueba; devuelven la URL a la que ir ([decisión 0017](decisiones/0017-stripe-en-modo-prueba-por-http-y-webhooks.md)) |
| `POST /stripe/webhook` | Stripe | Se comprueba la firma; primero se guarda el id del evento |
| `POST /demo/sandboxes` | público | Copia el negocio plantilla; ver [decisión 0012](decisiones/0012-demo-con-negocios-de-prueba-y-limites.md) |
| `POST /internal/jobs:drain` | GitHub Actions | Token en un secreto del repositorio |
| `GET /healthz` | público | Comprueba la base de datos con `select 1` |

Los errores siguen el RFC 9457 (`application/problem+json`), con un `type` fijo para cada error, por ejemplo `slot-taken`, `draft-superseded` o `quota-exhausted`.

## 8. Seguridad

- **Identidad**: sesiones de Better Auth en Next.js. El navegador pide a Next.js un JWT corto (5 minutos, `aud=inbox-api`, con `sub`, `tid` y `role`) y llama a FastAPI con él; FastAPI lo comprueba con el JWKS que publica Next.js ([decisión 0004](decisiones/0004-sesiones-con-better-auth-y-jwt-con-jwks.md)). En cada escritura se vuelve a mirar el rol en `memberships`.
- **Permisos**: cada consulta va en una transacción con `set local app.tenant_id`, y las políticas RLS comparan con ese valor. El rol de la aplicación no es dueño de las tablas y no tiene `BYPASSRLS`. Unas pruebas intentan leer y escribir datos de otro negocio en todas las tablas y esperan cero filas.
- **Enmarcado**: la página del chat solo puede ir en un iframe de las webs que el negocio permitió y de la propia aplicación (`frame-ancestors`, en `proxy.ts`); el resto de páginas, solo de la propia aplicación, para que otra web no pueda esconder «Aprobar y enviar» debajo de sus botones. Todas las respuestas llevan además `X-Content-Type-Options: nosniff`, `Referrer-Policy` y una `Permissions-Policy` que no pide cámara, micrófono, ubicación ni pagos.
- **Chat**: clave pública, lista de orígenes permitidos y límites de uso. El token de la conversación es aleatorio (32 bytes), se devuelve una vez, se guarda en hash y es la única forma de leer una conversación desde el chat.
- **Abusos**: límites por IP (un HMAC de la IP, nunca la IP en claro), por negocio y globales; tamaño máximo de mensaje; los negocios de prueba no envían emails.
- **Secretos**: solo en las variables de entorno de Vercel y GitHub. En los registros no se escribe el texto de los mensajes, ni emails, ni tokens: solo ids.
- **Webhooks**: se comprueba la firma de Stripe y se guarda el id del evento antes de procesarlo.

## 9. Límites y coste

Los planes gratuitos marcan el presupuesto ([decisión 0002](decisiones/0002-coste-cero-sin-tarjeta.md)). Todos los límites son variables de entorno, para ajustarlos si cambian los cupos sin volver a desplegar.

| Límite | Valor inicial | Por qué |
|---|---|---|
| Ejecuciones del agente al día, en total | 300 | Muy por debajo del cupo diario gratuito de Gemini (comprobar la cifra real en AI Studio antes de publicar) |
| Ejecuciones por negocio de prueba al día | 20 | Que un visitante no gaste la demo de todos |
| Conversaciones nuevas por IP y hora | 10 | Abusos del chat |
| Negocios de prueba a la vez | 50 | Almacenamiento de Neon |
| Conocimiento por negocio | 20 documentos, 1 MB en total | Cupo de embeddings y almacenamiento |
| Conexión SSE | 55 s, y el cliente vuelve a conectar | Duración de las funciones de Vercel y horas de cómputo de Neon |

Si se acaba un cupo, la ejecución se guarda con `outcome = 'quota_exhausted'`, la conversación muestra «El asistente está descansando; el equipo responderá a mano», y el trabajo se reintenta al día siguiente.

## 10. Observabilidad

- Registros JSON con `request_id`, `tenant_id`, `job_id` y `run_id`. El id de la petición vuelve en una cabecera de la respuesta y en cada error.
- `agent_runs` es el historial de la IA: modelo, tokens, tiempo, pasos y resultado.
- Una página «Uso» solo para el dueño: ejecuciones de hoy frente al límite, porcentaje de aprobados, porcentaje de editados (aprobados después de cambiarlos) y tiempo medio hasta aprobar. Con la respuesta automática, el porcentaje de editados mide solo las que revisa una persona; para el resto están las evaluaciones.

## 11. Pruebas

- **Unitarias del dominio** (pytest): cálculo de disponibilidad (zonas horarias, cambios de hora, horarios partidos, fin del día), troceado en fragmentos y validación de la salida.
- **De integración con Postgres real** (imagen `pgvector/pgvector` en CI): aislamiento RLS en todas las tablas, la restricción de exclusión, la cola con concurrencia (dos procesos, ningún trabajo procesado dos veces) e idempotencia de la aprobación.
- **Contrato**: CI vuelve a generar el OpenAPI y el cliente TypeScript; si hay diferencias, falla.
- **De principio a fin** (Playwright, con un modelo falso en vez del LLM): demo, mensaje del cliente, respuesta automática con horas libres, cita reservada cuando el cliente elige hora, y, con «Revisar antes de enviar», borrador editado y aprobado; además, accesibilidad con axe.
- **Evaluaciones del agente**: conversaciones escritas sobre el negocio de prueba, con las herramientas, datos y acciones que se esperan (por ejemplo «no puede inventarse un precio», «tiene que preguntar el servicio antes de ofrecer horas» o, en conversaciones de varios turnos, «“¿se puede más tarde?” no reserva nada»). En cada pull request se pasan contra respuestas del modelo grabadas (sin gastar cupo); cada semana, y a mano, contra el modelo real, y el informe se guarda como artefacto de CI ([decisión 0013](decisiones/0013-codigo-en-ingles-documentacion-en-espanol.md)).

## 12. Hitos

| | Objetivo | Terminado cuando |
|---|---|---|
| M0 ✅ | Esqueleto | Next.js y FastAPI desplegados en un proyecto de Vercel; Neon conectado; `/healthz` en verde; CI con lint, tipos y pruebas. Respondido S2; S1 se resuelve al montar la cola (M3) y S3 al empezar el agente (M4) |
| M1 ✅ | Negocios y acceso | Registrarse, crear un negocio, invitar al equipo (por enlace; el email de invitación llega con la cola en M3); pruebas de aislamiento RLS en verde, también con un usuario de base de datos como el de Neon; prueba de punta a punta con Playwright |
| M2 ✅ | Datos del negocio y disponibilidad | Servicios, recursos y horario (con zona horaria); endpoint y página de disponibilidad, con pruebas unitarias de horarios partidos, cambios de hora y Canarias |
| M3 ✅ | Chat y bandeja sin IA | El cliente escribe desde el chat (iframe con `frame-ancestors` según las webs permitidas), el equipo responde a mano, bandeja en directo con SSE, avisos por email en cola, límites de uso. S1 comprobado en producción el 30/11/2026: el aviso llega al instante |
| M4 ✅ | Agente | Conocimiento con embeddings, herramientas, borradores, aprobar con cita, panel «¿Por qué?», evaluaciones en CI |
| M5 ✅ | Demo y acabado | Negocios de prueba en `/demo` con usuario anónimo, chat del cliente junto a la bandeja, límites, página de uso, portada, evaluaciones del agente (12 escenarios grabados y reproducidos en CI; en vivo cada lunes), README con capturas y plan Pro con Stripe en modo de prueba (500 respuestas del asistente al día) |
| M6 ✅ | Respuesta automática | El asistente envía su respuesta al momento y reserva cuando el cliente elige hora; «Revisar antes de enviar» como ajuste; lo que no pasa las comprobaciones o es una segunda cita espera a una persona. Chat con el mensaje propio al instante, «escribiendo…» y mensajes que entran sin saltos. Evaluaciones de varios turnos ([decisión 0019](decisiones/0019-el-asistente-responde-solo-con-limites-en-codigo.md)) |

## 13. Spikes antes de M1

- **S1**: en el runtime de Python de Vercel, ¿termina siempre el trabajo programado para después de la respuesta (`BackgroundTasks` de FastAPI)? Si no, se procesa al principio de la siguiente petición y con la tarea programada; el diseño funciona de las dos formas.
  Cómo comprobarlo: escribir desde el chat de producción. Si el email "Nuevo mensaje de…" llega en segundos, `BackgroundTasks` termina en Vercel; si llega a los 10 minutos como mucho, lo está enviando el flujo programado *Drain job queue*. Lo que hay en M3: vaciado tras la respuesta y el flujo programado; vaciar al principio de la siguiente petición se añade solo si S1 sale mal.
  **Resultado (30/11/2026)**: al escribir desde el chat de producción, el email llegó al instante. `BackgroundTasks` termina en Vercel; el flujo programado queda como red de seguridad para los trabajos que fallen y se reintenten.
- **S2** ✅ (29/11/2026): Next.js en la raíz y FastAPI en `/api` en el mismo proyecto de Vercel. La reescritura `/api/v1/*` llega a la función Python en producción, `/healthz` responde con Neon (Postgres 18, Frankfurt), en local funciona con `next dev` + `uvicorn`, y la app de Python carga en unos 280 ms (objetivo: menos de 1,5 s).
- **S3** ✅ (30/11/2026): con la API compatible con OpenAI de Gemini (clave en `Authorization: Bearer`), las herramientas funcionan, y los embeddings de `gemini-embedding-001` a 768 dimensiones también. Detalles que salieron al probar: Gemini devuelve una «firma de pensamiento» con cada llamada a herramienta que hay que reenviar en el turno siguiente; sus embeddings no traen el campo `index` de OpenAI; y los modelos *flash* daban 503 por demanda mientras los *flash-lite* respondían, así que el agente prueba una lista de modelos en orden (`gemini-flash-lite-latest`, `gemini-3.5-flash-lite`). Con datos reales, una respuesta tarda de 2 a 4 s y usa de 2.000 a 7.000 tokens. El cupo diario exacto del plan gratuito se consulta en AI Studio; el agente se limita a 300 ejecuciones al día en total y 100 por negocio.
