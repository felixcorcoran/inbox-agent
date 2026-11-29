# 0011. Citas solapadas imposibles por una restricción de exclusión

Estado: Aceptada. Fecha: 29/11/2026.

## Contexto

Dos personas del equipo pueden aprobar a la vez dos borradores para el mismo hueco, o alguien puede dar una cita a mano mientras hay un borrador pendiente. Comprobar la disponibilidad en código y después insertar deja una carrera entre la comprobación y la inserción.

## Decisión

- Una cita guarda su tiempo como `tstzrange` `[inicio, fin)`.
- `exclude using gist (tenant_id with =, resource_id with =, during with &&) where (status = 'confirmed')` (necesita `btree_gist`). La base de datos rechaza cualquier cita confirmada que se solape con otra del mismo recurso, haga lo que haga el código.
- El cálculo de disponibilidad sigue en Python (horario en la zona horaria del negocio, duración del servicio, citas existentes) para ofrecer huecos. La restricción es la última defensa, no la lógica principal.
- Si al aprobar salta la restricción, se responde 409 `slot-taken`; el borrador sigue pendiente y se ofrecen al dueño los siguientes huecos libres.
- `unique (tenant_id, draft_id)` en las citas: aprobar dos veces el mismo borrador no puede crear dos citas.

## Consecuencias

- Correcto con cualquier concurrencia, sin bloqueos en la aplicación.
- Una prueba de integración lanza a la vez dos aprobaciones para el mismo hueco y espera exactamente una cita.
- Anular pone `status = 'cancelled'`, lo que libera el hueco, porque la restricción solo cubre las confirmadas.
- Ya comprobado en Postgres 16: una cita que se solapa se rechaza, y una que empieza justo cuando acaba la anterior entra.

## Alternativas descartadas

- **Comprobar e insertar con `select … for update` sobre el recurso**: correcto solo si todos los caminos del código se acuerdan de bloquear.
- **Índice único por hora de inicio**: no detecta los solapes parciales.
