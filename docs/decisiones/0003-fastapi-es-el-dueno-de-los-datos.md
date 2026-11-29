# 0003. FastAPI es el dueño del dominio y de los datos; Next.js, de la interfaz y el acceso

Estado: Aceptada; [0014](0014-el-token-identifica-la-base-de-datos-autoriza.md) permite a FastAPI leer solo las claves públicas de `auth.jwks`. Fecha: 29/11/2026.

## Contexto

Con Next.js y FastAPI en el mismo proyecto, los dos podrían hablar con Postgres. Dos que escriben en las mismas tablas acaban implementando las reglas dos veces (quién puede aprobar, cómo se valida una cita), o saltándoselas una.

## Decisión

- **FastAPI** es el único que lee y escribe las tablas del dominio, y el único dueño de las migraciones (Alembic).
- **Next.js** pinta la interfaz y gestiona el inicio de sesión. Better Auth guarda sus tablas en un esquema aparte, `auth`, que FastAPI no lee nunca.
- El contrato es el documento OpenAPI de FastAPI. A partir de él se genera un cliente TypeScript (`openapi-typescript` + `openapi-fetch`) en `lib/api/`; CI lo vuelve a generar y falla si no coincide con el que hay en el repositorio.
- El panel llama a FastAPI desde el navegador con un JWT ([0004](0004-sesiones-con-better-auth-y-jwt-con-jwks.md)). Los server components que necesitan datos llaman a FastAPI con el mismo token.

## Consecuencias

- Todas las reglas de negocio están en un solo sitio, probadas en Python.
- Cambiar un endpoint cambia los tipos de TypeScript: un cambio incompatible rompe la comprobación de tipos del frontend en el mismo pull request.
- Las páginas renderizadas en el servidor tienen un salto más (dentro de la misma región), aceptable.

## Alternativas descartadas

- **Server actions de Next.js escribiendo en la base de datos y FastAPI solo para el agente**: menos código al principio, pero las reglas quedan repartidas entre dos lenguajes.
- **tRPC o un cliente escrito a mano**: no hay un contrato único compartido con Python.
