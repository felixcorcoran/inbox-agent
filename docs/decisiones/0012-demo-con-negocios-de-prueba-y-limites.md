# 0012. Un negocio de prueba por visitante y límites de uso

Estado: Aceptada. Fecha: 29/11/2026.

## Contexto

Quien hace la selección y los posibles clientes tienen que poder probar el producto en 30 segundos sin registrarse. Un único negocio de demo compartido enseñaría a cada visitante lo que escribieron los demás (a veces ofensivo, a veces personal). Y los cupos gratuitos ([0002](0002-coste-cero-sin-tarjeta.md)) tienen que aguantar a un visitante que automatice el chat.

## Decisión

- `/demo` llama a `POST /demo/sandboxes`: copia un negocio plantilla («Peluquería Demo»: servicios, equipo, horario, conocimiento y dos conversaciones de ejemplo) en un negocio nuevo con `is_demo = true` y `expires_at = now() + 24 h`, y deja al visitante dentro como dueño anónimo solo de ese negocio. Los fragmentos copiados reutilizan los embeddings de la plantilla, así que crear un negocio de prueba no gasta llamadas de embeddings.
- La página enseña el chat del cliente y la bandeja del dueño uno al lado del otro, para que una sola persona haga los dos papeles.
- Los negocios de prueba **no envían nunca emails** y no pueden añadir más de 20 KB de conocimiento.
- Límites, todos configurables: 20 ejecuciones del agente por negocio de prueba al día, 300 al día en total, 10 conversaciones nuevas por IP y hora y 50 negocios de prueba a la vez (a partir de ahí se recicla el más antiguo). Los contadores están en `usage_counters` (ventanas fijas) y se usan con `hit_rate_limit()`; las IP solo se guardan como HMAC.
- Al llegar a un límite, la interfaz lo dice claro («El asistente de la demo ha gastado lo de hoy; aún puedes responder a mano»), y la ejecución se guarda como `quota_exhausted`.
- Un trabajo diario borra los negocios de prueba caducados (borrado en cascada).

## Consecuencias

- Ningún visitante ve los datos de otro, y lo que escribe desaparece en un día.
- La mayor parte del uso de la demo son las conversaciones de ejemplo, que no llaman al modelo.
- La plantilla son datos de ejemplo dentro del repositorio, así que las evaluaciones ([0013](0013-codigo-en-ingles-documentacion-en-espanol.md)) se pasan sobre el mismo negocio que ven los visitantes.

## Alternativas descartadas

- **Un solo negocio de demo compartido que se reinicia cada noche**: los visitantes verían los mensajes de los demás.
- **Pedir registro**: la mayoría de la gente de selección no lo probaría.
