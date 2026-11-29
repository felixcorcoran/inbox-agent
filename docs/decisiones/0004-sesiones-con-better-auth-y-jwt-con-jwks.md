# 0004. Sesiones con Better Auth y JWT cortos que FastAPI comprueba con JWKS

Estado: Aceptada, precisada por [0014](0014-el-token-identifica-la-base-de-datos-autoriza.md). Fecha: 29/11/2026.

## Contexto

Se inicia sesión a través de Next.js. FastAPI tiene que saber quién llama, para qué negocio y con qué rol, sin compartir un secreto con Next.js y sin un proveedor de identidad de pago. En otro proyecto usé Keycloak, pero necesita un servidor siempre encendido ([0001](0001-nextjs-y-fastapi-en-un-proyecto-de-vercel.md), [0002](0002-coste-cero-sin-tarjeta.md)).

## Decisión

- **Better Auth** en Next.js: email y contraseña y enlaces mágicos (por Resend), sesiones en cookies HTTP-only y tablas en el esquema `auth`.
- El plugin JWT de Better Auth emite **tokens con firma asimétrica** (EdDSA) que duran 5 minutos, con `iss`, `aud=inbox-api`, `sub`, `tid` (negocio actual) y `role`. Sus claves públicas se publican en `/api/auth/jwks`.
- FastAPI comprueba firma, `iss`, `aud` y `exp` con el JWKS guardado en caché, y **vuelve a mirar el rol en `memberships` en cada escritura**. El token dice quién eres; la base de datos dice qué puedes hacer ahora.
- Cambiar de negocio pide un token nuevo con otro `tid`; si no hay membresía, falla.

## Consecuencias

- No hay secreto compartido: si se filtra la configuración de FastAPI, no se pueden fabricar sesiones.
- Quitar a alguien del equipo tiene efecto inmediato en las escrituras (por la comprobación de membresía) y en 5 minutos en las lecturas.
- El frontend tiene que renovar tokens: un pequeño envoltorio de `fetch` lo hace antes de que caduquen y al recibir un 401.

## Alternativas descartadas

- **Planes gratuitos de Clerk o Auth0**: funcionan, pero son una dependencia externa para algo que resuelve una librería, y enseñan menos.
- **Secreto HS256 compartido**: más sencillo, pero cualquier servicio que puede comprobar también puede falsificar.
- **Keycloak**: no hay alojamiento gratuito que se quede encendido.
