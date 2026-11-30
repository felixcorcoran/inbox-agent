# 0015. Disponibilidad: horario en hora local, cuentas en UTC

Estado: Aceptada. Fecha: 30/11/2026.

## Contexto

El agente va a ofrecer huecos a clientes reales ([0006](0006-la-ia-propone-una-persona-aprueba.md)), así que el cálculo de disponibilidad tiene que acertar siempre, también en los casos raros: horarios partidos (10:00-14:00 y 17:00-20:00, lo normal en España), negocios en Canarias y las dos noches al año en que cambia la hora.

Al escribir las pruebas apareció la trampa de Python: sumar un `timedelta` a un `datetime` con zona horaria de `zoneinfo` suma **hora de reloj**, no tiempo real, y comparar dos de esos `datetime` ignora el cambio de hora. 01:30 + 30 minutos daba "02:00" la noche en que esa hora no existe.

## Decisión

- **El horario se guarda en hora de reloj del negocio** (`time` sin zona, más `tenants.timezone`). Una peluquería abre a las 10:00 haya cambiado la hora o no.
- **Toda la aritmética se hace en UTC.** Cada hora de reloj se convierte a un instante UTC al principio, y la duración de una cita es tiempo real: un corte de 60 minutos dura 60 minutos aunque esa noche cambie la hora.
- **Horas que no existen** (el salto de 02:00 a 03:00 en marzo) no se ofrecen. **Horas que pasan dos veces** (de 02:00 a 03:00 en octubre) se ofrecen solo la primera vez.
- **Reglas fijas por ahora**: un hueco cada 15 minutos desde la apertura de cada tramo, la cita tiene que acabar antes del cierre del tramo, como pronto dentro de una hora, y como mucho 14 días por consulta.
- **Todas las personas o puestos activos pueden hacer todos los servicios.** Un hueco lista quién está libre durante toda la cita.
- El cálculo es una función pura (`backend/inbox_api/domain/availability.py`) que recibe el horario, las ocupaciones y la hora actual. No lee la base de datos ni el reloj, así que se prueba sin nada alrededor.
- El horario se guarda **entero de una vez** (`PUT`): se valida la semana completa (tramos que se solapan, tramos que cierran antes de abrir) y se sustituye en una transacción.

## Consecuencias

- Las pruebas fijan los dos cambios de hora de 2027 en Madrid y el caso de Canarias; un cambio que rompa uno de ellos falla en CI.
- Las citas ocupadas se restan desde que existan (M4): la función ya acepta ocupaciones y está probada con ellas.
- Que alguien haga solo algunos servicios, pausas entre citas o vacaciones se pueden añadir como entradas nuevas a la misma función sin cambiar lo que ya hay.

## Alternativas descartadas

- **Guardar el horario en UTC**: un negocio que abre a las 10:00 pasaría a abrir a las 11:00 al cambiar la hora.
- **Cuentas con `datetime` en hora local**: es justo el fallo que encontraron las pruebas.
- **Una librería de calendarios**: el cálculo cabe en unas 100 líneas que se pueden leer y probar.
