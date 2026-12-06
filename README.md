# inbox-agent

[Read in English](README.en.md)

Una recepción con IA para pequeños negocios. Los clientes escriben desde un chat en la web del negocio. Un agente responde al momento con los datos del propio negocio (servicios, precios, horario, huecos libres, notas) y reserva la cita cuando el cliente elige una hora libre. **Lo que no sale de esos datos no se envía: espera a una persona.** Si el negocio lo prefiere, puede revisar cada respuesta antes de enviarla.

**[Pruébalo sin registrarte →](https://inbox-agent-rust.vercel.app/demo)** Crea una peluquería de prueba solo para ti, con el chat del cliente al lado de la bandeja. Se borra al día siguiente.

![La demo con el chat del cliente al lado. Lucía pregunta por el precio de un corte, un hueco el martes por la tarde y dónde aparcar. El asistente contesta al momento con el precio, el aparcamiento y un hueco a las 17:00, sin reservar nada. Cuando Lucía dice que le va bien, reserva la cita y se lo confirma. La conversación ya no está pendiente en la bandeja.](docs/capturas/demo-bandeja-y-chat.png)

Si el negocio revisa las respuestas antes de enviarlas, la bandeja enseña la que prepara el asistente, con la cita que reservará, la nota de la que saca el dato y los pasos que siguió («¿Por qué?»). Las dos capturas están hechas en la demo pública, con Gemini de verdad:

![Borrador del asistente después de que Lucía elija las 17:00: la cita que se reservará al aprobar, con Javi el martes a las 17:00, la nota del aparcamiento de la que saca el dato y los pasos que dio.](docs/capturas/borrador.png)

Cuando el cliente elige hora, o al aprobar la respuesta, la cita queda en la agenda:

![Agenda con la cita de Lucía, corte de pelo con Javi.](docs/capturas/agenda.png)

## Qué hay dentro

- [Diseño](docs/diseno.md): alcance, arquitectura, flujos, modelo de datos, API, agente, seguridad, límites, pruebas e hitos.
- [19 decisiones de arquitectura](docs/decisiones/README.md), cada una con su contexto, sus consecuencias y lo que se descartó.
- Pruebas que comprueban las garantías de verdad: aislamiento entre negocios en todas las tablas y rutas (también con un usuario de base de datos como el de Neon), citas que no pueden solaparse, aprobaciones que se pueden reintentar, pruebas de punta a punta en escritorio y móvil con comprobaciones de accesibilidad, y [evaluaciones del asistente](#evaluaciones-del-asistente) grabadas de Gemini.

El código, sus comentarios y los commits van en inglés; la documentación, en español ([decisión 0013](docs/decisiones/0013-codigo-en-ingles-documentacion-en-espanol.md)). La interfaz está en español y en inglés, según el navegador, con un botón para cambiar ([decisión 0018](docs/decisiones/0018-interfaz-en-dos-idiomas-sin-idioma-en-la-url.md)).

## Tres reglas que lo condicionan todo

1. **Casi no cuesta nada tenerlo en marcha.** Todo funciona con planes gratuitos y sin tarjeta. La única excepción es la clave de Gemini de la demo pública: es de pago, para no depender del límite por minuto del plan gratuito, y la app la limita a 300 respuestas del asistente al día en total, así que el gasto máximo está acotado. Si se acaba un cupo, la función se para con un aviso claro. Ver [decisión 0002](docs/decisiones/0002-coste-cero-sin-tarjeta.md).
2. **Cualquiera lo prueba en 30 segundos** sin registrarse: `/demo` abre un negocio de prueba con el chat del cliente y la bandeja del dueño, uno al lado del otro.
3. **El asistente responde solo; los límites están en el código.** Las herramientas del modelo no cambian nada. Lo que envía y reserva es el mismo paso que usaría una persona, que vuelve a comprobar el hueco, y la base de datos impide las citas solapadas. Una respuesta con datos que no salen del negocio, o una segunda cita en la misma conversación, espera a una persona. Ver decisiones [0006](docs/decisiones/0006-la-ia-propone-una-persona-aprueba.md) y [0019](docs/decisiones/0019-el-asistente-responde-solo-con-limites-en-codigo.md).

## Stack

| Capa | Elección |
|---|---|
| Web | Next.js (App Router), React, TypeScript, TanStack Query, Tailwind CSS |
| API y agente | Python, FastAPI, Pydantic v2, SQLAlchemy Core, Alembic |
| Datos | PostgreSQL en Neon con pgvector y seguridad a nivel de fila (RLS) |
| IA | Gemini (plan gratuito) detrás de un puerto; se pueden añadir Claude u OpenAI |
| Acceso | Better Auth en Next.js; FastAPI comprueba los JWT con JWKS |
| Email / cobros | Resend (gratuito) / Stripe en modo de prueba |
| Alojamiento / CI | Un proyecto de Vercel Hobby / GitHub Actions |

## Cómo está hecho

Lo desarrollo con [Claude Code](https://claude.com/claude-code) como asistente. Las decisiones son mías: qué construir, el diseño y cada decisión de arquitectura (están razonadas en [`docs/decisiones/`](docs/decisiones/README.md)). También reviso cada cambio antes de que entre. La IA me ayuda a escribir más rápido; las pruebas contra una base de datos real y el CI comprueban que lo escrito hace lo que dice.

## En local

Hace falta Node 22, [uv](https://docs.astral.sh/uv/) y un Postgres 18 con pgvector, la versión que usa Neon (por ejemplo `docker run -p 5432:5432 -e POSTGRES_PASSWORD=postgres pgvector/pgvector:pg18`).

```sh
cp .env.example .env          # y pon tu DATABASE_URL
npm install
uv sync
uv run alembic upgrade head   # crea las extensiones (y, más adelante, las tablas)

uv run uvicorn api.index:app --port 8000   # API en :8000
npm run dev                                # web en :3000; /api/v1/* va a la API
```

Sin `RESEND_API_KEY`, los emails (confirmación, contraseña olvidada) no se envían: se escriben en la consola de `npm run dev`, con su enlace. Para no tener que confirmar el email en local, pon `AUTH_REQUIRE_EMAIL_VERIFICATION=false` en `.env`.

Comprobaciones (las mismas que CI):

```sh
npm run lint && npm run format:check && npm run typecheck && npm run build
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
npx playwright test          # de punta a punta: arranca la API y la web
npm run api:types            # tras cambiar la API: regenera lib/api y haz commit
```

### Evaluaciones del asistente

Once escenarios escritos sobre el negocio de la demo ([`backend/evals/scenarios.py`](backend/evals/scenarios.py)): precios, citas, dónde aparcar, un servicio que no existe, un precio «a consultar», un intento de manipularlo… Cada uno dice qué herramientas debe usar, qué tiene que decir y qué no puede decir nunca.

```sh
uv run python backend/evals/run.py            # reproduce las respuestas grabadas: sin red ni cupo (es lo que hace CI)
uv run python backend/evals/run.py --record   # pregunta al modelo real y graba (tras cambiar prompt, herramientas o escenarios)
uv run python backend/evals/run.py --live     # pregunta al modelo real sin grabar (lo hace un flujo cada lunes)
```

Al reproducir, cada petición se compara por su hash con la grabada: si cambian el prompt, las herramientas o los datos, la prueba falla y pide volver a grabar.

### Variables de entorno

| Variable | Dónde | Para qué |
|---|---|---|
| `DATABASE_URL` | Vercel, local | Postgres. En Vercel, la URL *pooled* de Neon |
| `BETTER_AUTH_SECRET` | Vercel, local | Firma las cookies de sesión. Larga y aleatoria |
| `BETTER_AUTH_URL` | Vercel, local | URL pública de la web (`http://localhost:3000` en local) |
| `RESEND_API_KEY`, `EMAIL_FROM` | Vercel | Envío de emails. Sin ellas, se escriben en la consola |
| `NEON_DATABASE_URL` | GitHub, entorno `production` | La usa el flujo *Migrate production database* para aplicar las migraciones |
| `INTERNAL_TOKEN` | Vercel y GitHub (secreto del entorno `production`) | El mismo valor en los dos: protege el endpoint con el que el flujo *Drain job queue* vacía la cola cada 10 minutos |
| `APP_URL` | GitHub, variable del entorno `production` | Dirección pública de la web (la de `BETTER_AUTH_URL`), para ese mismo flujo |
| `GEMINI_API_KEY` | Vercel | Clave del modelo (plan gratuito de Gemini). Sin ella, el asistente no prepara respuestas y el equipo responde a mano |
| `LLM_MODELS`, `LLM_BASE_URL` | Vercel (opcional) | Modelos a probar en orden y API compatible con OpenAI que se usa ([decisión 0016](docs/decisiones/0016-el-modelo-por-la-api-compatible-con-openai.md)) |
| `LLM_FAKE` | Local, pruebas | `true`: un modelo con guion, sin clave ni cupo |
| `GEMINI_API_KEY` | GitHub, secreto del entorno `production` | Para el flujo semanal *Agent evals (live model)* |
| `STRIPE_SECRET_KEY` | Vercel (opcional) | Clave `sk_test_` de Stripe en modo de prueba. Sin ella no se ofrece el plan Pro |
| `STRIPE_WEBHOOK_SECRET` | Vercel (opcional) | Secreto `whsec_` del webhook `/api/v1/stripe/webhook` ([decisión 0017](docs/decisiones/0017-stripe-en-modo-prueba-por-http-y-webhooks.md)) |
| `AGENT_RUNS_PER_DAY` | Vercel (opcional) | Tope de respuestas del asistente al día sumando todos los negocios (300 por defecto). Acota el gasto de una clave de pago |
| `IP_HASH_SECRET` | Vercel (opcional) | Clave para guardar las IP solo como hash en los límites de uso. Si falta, se usa `BETTER_AUTH_SECRET` |

Las pruebas de la API usan una base de datos real: `DATABASE_URL` tiene que apuntar a una base de datos vacía que se pueda borrar.
