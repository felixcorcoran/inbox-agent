# 0019. El asistente responde solo; los límites están en el código

Estado: Aceptada. Fecha: 06/12/2026. Sustituye en parte a la [0006](0006-la-ia-propone-una-persona-aprueba.md).

## Contexto

La [decisión 0006](0006-la-ia-propone-una-persona-aprueba.md) hacía que cada respuesta esperase a que alguien del equipo la aprobara. Al probar la demo de punta a punta salieron dos problemas:

- **El producto aporta poco si alguien tiene que estar encima de cada mensaje.** El cliente que pregunta un precio a las once de la noche espera hasta la mañana siguiente, que es justo lo que el negocio quería evitar. La promesa «una respuesta lista en el bolsillo» no basta: el valor está en contestar al momento.
- **Aprobar una propuesta reservaba antes de que el cliente aceptara.** El asistente proponía «mañana a las 10:00» y, al aprobar, la cita quedaba hecha. Si el cliente contestaba después «¿se puede más tarde?», la cita de las 10:00 ya estaba reservada. El fallo no era del modelo sino del orden de los pasos.

Lo que protegía la aprobación (un precio inventado, dos citas a la misma hora, una inyección de instrucciones) se puede proteger casi todo en el código, que no depende de que alguien esté mirando.

## Decisión

- **Por defecto, el asistente envía su respuesta al momento.** Pasa por el mismo `approve` de siempre, en la misma transacción, con `assistant` como quien decide y reserva. Nada nuevo puede cambiar datos.
- **Revisar antes de enviar es un ajuste por negocio** (`tenants.review_replies`). Con él activo, todo funciona como en la 0006.
- **Lo que sigue esperando a una persona, aunque el negocio no revise:**
  - una respuesta que no pasa las comprobaciones de la [0008](0008-busqueda-con-pgvector-y-citas-comprobadas.md) (un precio o una hora que no sale de los datos, una cita a un texto que no se consultó, una cita que el asistente no comprobó);
  - una segunda cita en una conversación que ya tiene una pendiente: el asistente no puede anular ni cambiar citas, y pedir varias puede ser un error o un ataque;
  - una cita cuyo hueco se ha ocupado entre la propuesta y el envío.
- **Cuando el asistente no sabe algo, contesta igualmente** («lo consultamos y te decimos algo») y la conversación se queda en «Por responder» para el equipo.
- **Las citas van por pasos, y solo se reserva lo que el cliente elige.** El asistente pregunta el servicio si no lo sabe, ofrece dos o tres horas libres y solo adjunta la cita (`propose_booking`) cuando el cliente ha elegido una hora concreta. «¿Se puede más tarde?» no es un sí. Está en el prompt y en evaluaciones de varios turnos que lo comprueban: «más tarde» no reserva nada, y «la de las 10:30» reserva las 10:30.

## Consecuencias

- El cliente tiene respuesta en segundos, y la cita queda reservada en cuanto elige hora. El chat lo enseña: su mensaje aparece al instante y el negocio sale «escribiendo…» mientras llega la respuesta.
- Una inyección de instrucciones, como mucho, produce una respuesta mala que el cliente ve. Sigue sin poder llegar a otros negocios, reservar más de una cita, gastar dinero ni escribir a nadie más: esos límites están en las herramientas, en `approve` y en la base de datos, no en el prompt.
- Que el asistente reserve solo cuando el cliente elige hora es una regla del prompt, no un control. Si se salta, el daño es una cita que el cliente no pidió exactamente, en un hueco libre de verdad y con un mensaje que lo dice; las evaluaciones lo vigilan en cada cambio.
- El porcentaje de borradores editados ya no mide la calidad de todos, solo de los que revisa una persona. La medida que queda para el resto son las evaluaciones.

## Alternativas descartadas

- **Mantener la aprobación para todo**: es lo más seguro, pero deja el producto en un borrador que alguien tiene que mandar.
- **Enviar solo las respuestas sin cita y aprobar las que reservan**: el cliente que ya ha elegido hora es el que más prisa tiene, y la reserva está protegida por la restricción de exclusión y la nueva comprobación del hueco.
- **Reservar en firme al proponer y liberar si el cliente no acepta**: bloquea huecos que quizá nadie quiere y necesita un proceso que los libere; preguntar antes es más simple y más claro para el cliente.
