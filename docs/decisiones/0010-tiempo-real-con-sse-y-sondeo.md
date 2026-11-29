# 0010. Tiempo real con SSE y sondeo corto, sin WebSockets

Estado: Aceptada. Fecha: 29/11/2026.

## Contexto

El dueño tiene que ver los mensajes y borradores nuevos sin recargar, y ver cómo se escribe un borrador regenerado. Las funciones serverless no pueden mantener WebSockets ([0001](0001-nextjs-y-fastapi-en-un-proyecto-de-vercel.md)). Cada segundo que una función o la base de datos siguen despiertas gasta cupo gratuito ([0002](0002-coste-cero-sin-tarjeta.md)).

## Decisión

- **Novedades de la bandeja**: `GET /threads/{id}/events` y `GET /inbox/events` son Server-Sent Events. Por dentro, la función pregunta cada 2 s con una consulta barata («¿hay algo más nuevo que X?»), envía los eventos (`message.created`, `draft.created`, `draft.decided`) y cierra a los 55 s; el `EventSource` del navegador vuelve a conectar con `Last-Event-ID`. El canal solo está abierto mientras la página está visible (Page Visibility API).
- **Regenerar**: el agente se ejecuta dentro de la petición y envía `token`, `tool_call` y `draft` según van saliendo.
- **Chat del cliente**: sondeo normal cada 5 s mientras el chat está abierto, después cada 30 s, y se para tras 10 minutos sin actividad.
- Los datos los guarda TanStack Query; los eventos invalidan o actualizan la caché, así que si se corta el canal solo se pierde frescura.

## Consecuencias

- Las novedades llegan en unos 2 s, suficiente para una bandeja.
- No se gasta cómputo cuando nadie mira, así que Neon puede apagarse.
- Si algún día hace falta empuje de verdad, el bucle de dentro se puede cambiar por `LISTEN/NOTIFY` de Postgres detrás de un pequeño proceso siempre encendido, o por un servicio de tiempo real, sin tocar el formato de los eventos.

## Alternativas descartadas

- **WebSockets**: necesitan un servidor siempre encendido.
- **Planes gratuitos de servicios de tiempo real (Pusher, Ably, Supabase Realtime)**: otro proveedor y otro cupo, para una bandeja que va bien con 2 s.
