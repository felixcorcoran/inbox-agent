# Decisiones de arquitectura

Cada registro cuenta el contexto, la decisión, sus consecuencias y lo que se descartó. Una vez aceptado no se edita: si cambia de idea, se escribe otro que lo sustituye.

| # | Decisión | Estado |
|---|---|---|
| [0001](0001-nextjs-y-fastapi-en-un-proyecto-de-vercel.md) | Next.js y FastAPI en un solo proyecto de Vercel | Aceptada |
| [0002](0002-coste-cero-sin-tarjeta.md) | Coste cero: planes gratuitos y ninguna tarjeta | Aceptada |
| [0003](0003-fastapi-es-el-dueno-de-los-datos.md) | FastAPI es el dueño del dominio y de los datos; Next.js, de la interfaz y el acceso | Aceptada |
| [0004](0004-sesiones-con-better-auth-y-jwt-con-jwks.md) | Sesiones con Better Auth y JWT cortos que FastAPI comprueba con JWKS | Aceptada |
| [0005](0005-varios-negocios-con-rls-y-claves-compuestas.md) | Varios negocios en un esquema, con RLS y claves compuestas | Aceptada |
| [0006](0006-la-ia-propone-una-persona-aprueba.md) | La IA propone, una persona aprueba | Sustituida en parte por 0019 |
| [0007](0007-herramientas-sin-framework-de-agentes.md) | Herramientas sin framework de agentes, detrás de un puerto | Aceptada |
| [0008](0008-busqueda-con-pgvector-y-citas-comprobadas.md) | Búsqueda con pgvector y citas comprobadas en el servidor | Aceptada |
| [0009](0009-postgres-como-cola-de-trabajos.md) | Postgres como cola de trabajos, sin proceso siempre encendido | Aceptada |
| [0010](0010-tiempo-real-con-sse-y-sondeo.md) | Tiempo real con SSE y sondeo corto, sin WebSockets | Aceptada |
| [0011](0011-citas-solapadas-imposibles.md) | Citas solapadas imposibles por una restricción de exclusión | Aceptada |
| [0012](0012-demo-con-negocios-de-prueba-y-limites.md) | Un negocio de prueba por visitante y límites de uso | Aceptada |
| [0013](0013-codigo-en-ingles-documentacion-en-espanol.md) | Código en inglés, documentación en español; pruebas con Postgres real y evaluaciones grabadas | Aceptada |
| [0014](0014-el-token-identifica-la-base-de-datos-autoriza.md) | El token identifica; la base de datos autoriza (precisa 0004 y 0005) | Aceptada |
| [0015](0015-disponibilidad-en-hora-local-cuentas-en-utc.md) | Disponibilidad: horario en hora local, cuentas en UTC | Aceptada |
| [0016](0016-el-modelo-por-la-api-compatible-con-openai.md) | El modelo, por la API compatible con OpenAI; el borrador, como herramienta (precisa 0007) | Aceptada |
| [0017](0017-stripe-en-modo-prueba-por-http-y-webhooks.md) | Stripe en modo de prueba, por HTTP plano; el plan lo decide el webhook | Aceptada |
| [0018](0018-interfaz-en-dos-idiomas-sin-idioma-en-la-url.md) | Interfaz en español y en inglés, sin el idioma en la URL | Aceptada |
| [0019](0019-el-asistente-responde-solo-con-limites-en-codigo.md) | El asistente responde solo; los límites están en el código (sustituye en parte a 0006) | Aceptada |
