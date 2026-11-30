# 0009. Postgres como cola de trabajos, sin proceso siempre encendido

Estado: Aceptada. Fecha: 29/11/2026; aceptada el 30/11/2026 tras el spike S1: en Vercel, el trabajo programado tras la respuesta termina y el aviso llega al instante.

## Contexto

Preparar una respuesta tarda varios segundos y tiene que aguantar fallos: el modelo tarda demasiado, se acaba el cupo, la función se corta a medias. Enviar un email no puede perderse si el proveedor está caído, ni deshacer una cita. No hay ningún proceso que se quede encendido ([0001](0001-nextjs-y-fastapi-en-un-proyecto-de-vercel.md)) ni presupuesto para Redis o un servicio de colas ([0002](0002-coste-cero-sin-tarjeta.md)).

## Decisión

- Una tabla `jobs` en Postgres. El trabajo se inserta **en la misma transacción** que el cambio que lo provoca (mensaje del cliente, borrador aprobado, documento nuevo): el patrón outbox sin un proceso aparte que lo reparta.
- `unique (tenant_id, kind, idempotency_key)` hace que encolar sea idempotente, y los manejadores también lo son (por ejemplo, un borrador por versión de la conversación y una cita por borrador).
- Reclamar: `claim_jobs(n)` coge los trabajos listos con `for update skip locked`, pone `status = 'running'` y `locked_until = now() + 2 min`, y suma uno a `attempts`. Un trabajo cuyo bloqueo ha caducado vuelve a estar listo.
- Fallos: se reintenta con espera exponencial (`run_after`) hasta `max_attempts`, y después pasa a `failed`, visible para el dueño. Quedarse sin cupo no es un fallo: el trabajo se aplaza al día siguiente sin gastar un intento.
- **Se vacía de tres formas**, todas con la misma función:
  1. justo después de la respuesta que lo encoló (`BackgroundTasks` de FastAPI, si el spike S1 confirma que termina en Vercel);
  2. al principio de la siguiente petición a la API de ese negocio (un trabajo como mucho, con un tiempo máximo);
  3. una GitHub Action programada cada 10 minutos llama a `POST /internal/jobs:drain` con un token.

## Consecuencias

- Ninguna infraestructura más, y encolar va en la misma transacción que los datos.
- En el peor caso, un borrador tarda hasta 10 minutos. Al cliente siempre se le dice «el equipo te responde enseguida», y sigue siendo verdad.
- GitHub puede retrasar o saltarse ejecuciones programadas; las otras dos formas cubren la mayoría de los casos.
- A esta escala (cientos de trabajos al día) Postgres va sobrado. Si algún día crece, la tabla se traslada directamente a una cola de verdad.

## Alternativas descartadas

- **Planes gratuitos de Upstash QStash o Redis**: valdrían, pero es otro proveedor, y encolar ya no iría en la misma transacción que los datos.
- **Ejecutar el agente dentro de la petición del cliente**: lento para el cliente, y se pierde si la función se corta.
