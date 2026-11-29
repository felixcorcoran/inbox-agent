# 0014. El token identifica; la base de datos autoriza

Estado: Aceptada. Fecha: 29/11/2026. Precisa [0004](0004-sesiones-con-better-auth-y-jwt-con-jwks.md) y [0005](0005-varios-negocios-con-rls-y-claves-compuestas.md).

## Contexto

Al empezar M1 salieron tres problemas con lo que decían 0004 y 0005:

1. 0004 metía en el JWT el negocio actual (`tid`) y el rol. Para eso Next.js tendría que leer las membresías, que son de FastAPI ([0003](0003-fastapi-es-el-dueno-de-los-datos.md)), y cambiar de negocio obligaría a pedir otro token.
2. FastAPI iba a descargar el JWKS por HTTP desde Next.js. En Vercel, las URLs de los despliegues que no son de producción están protegidas con inicio de sesión, así que esa llamada de servidor a servidor fallaría en las vistas previas.
3. 0005 hablaba de un rol de conexión distinto del dueño de las tablas. Eso son dos credenciales que guardar y rotar en Neon, Vercel y GitHub.

## Decisión

- **El JWT solo identifica**: `sub` (id de usuario), `email` y `name`, con `iss=inbox-agent`, `aud=inbox-api` y 5 minutos de vida. No lleva negocio ni rol.
- **El negocio va en la URL** (`/api/v1/tenants/{tenant_id}/…`) y **FastAPI comprueba la membresía en cada petición**, en la misma transacción que el resto de la consulta. Si no eres miembro, la respuesta es 404, no 403, para no revelar que el negocio existe.
- **Las claves públicas se leen de `auth.jwks`** en la base de datos y se guardan en memoria por `kid`; si llega un `kid` desconocido se vuelve a leer, como mucho una vez por minuto. El rol de la aplicación solo tiene permiso de lectura sobre las columnas públicas (`id`, `publicKey`, `alg`, `crv`, `expiresAt`), nunca sobre `privateKey`.
- **Una sola credencial de conexión.** Cada transacción de FastAPI empieza con `set local role inbox_app`, más `app.user_id` y `app.tenant_id`. `inbox_app` no puede iniciar sesión, no tiene `BYPASSRLS` y solo tiene los permisos que le dan las migraciones. Las políticas RLS se aplican a ese rol.
- **RLS activada, no forzada.** Así el dueño de las tablas (migraciones y funciones `security definer` como `create_tenant` o `accept_invitation`) no queda bloqueado por las políticas, y la aplicación nunca actúa como dueño.
- Los nombres y emails del equipo se copian del token a `memberships` al entrar en el negocio, para que FastAPI no tenga que leer el esquema `auth`.

## Consecuencias

- Cambiar de negocio es cambiar de URL; un mismo token sirve para todos.
- Una consulta más por petición (la membresía), dentro de la misma transacción: despreciable a esta escala.
- Quitar a alguien del equipo corta su acceso en la siguiente petición, no en 5 minutos.
- FastAPI depende de una tabla de Better Auth, pero solo de cuatro columnas públicas, y una prueba lo comprueba.
- Hay que recordar `set local role` en cada transacción; lo hace una sola dependencia de FastAPI, y una prueba comprueba que sin ella no se ve nada.

## Alternativas descartadas

- **Negocio y rol en el token**: obliga a Next.js a conocer las membresías y deja el rol desfasado hasta que caduque el token.
- **JWKS por HTTP con el secreto de bypass de Vercel**: otro secreto más, solo para leer una clave pública que ya está en la base de datos.
- **Dos usuarios de base de datos**: más aislamiento en teoría, pero el doble de credenciales para el mismo resultado práctico que `set local role`.
