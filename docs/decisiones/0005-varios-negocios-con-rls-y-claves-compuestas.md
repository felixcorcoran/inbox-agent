# 0005. Varios negocios en un esquema, con RLS y claves compuestas

Estado: Aceptada, precisada por [0014](0014-el-token-identifica-la-base-de-datos-autoriza.md). Fecha: 29/11/2026.

## Contexto

Muchos negocios comparten una base de datos. Que se mezclen sus datos (una peluquería viendo los clientes de otra) es el peor error que puede tener este producto. La defensa habitual, poner `where tenant_id = :tid` en cada consulta, falla la primera vez que alguien se lo olvida.

## Decisión

Tres capas, para que un solo descuido no baste:

1. **Aplicación**: cada función de acceso a datos toma el negocio del contexto de la petición, nunca del cuerpo.
2. **Seguridad a nivel de fila**: cada tabla de un negocio tiene RLS activada y forzada, con la política `tenant_id = current_setting('app.tenant_id')::uuid`. Cada petición abre una transacción y ejecuta `set local app.tenant_id = …`. La aplicación se conecta con un rol que no es dueño de las tablas y no tiene `BYPASSRLS`. Sin ese valor, las consultas no devuelven nada.
3. **Claves compuestas**: las claves primarias son `(tenant_id, id)` y las foráneas `(tenant_id, x_id)`, así que una fila no puede apuntar a la de otro negocio aunque se conozcan los dos ids.

Las tablas que se leen antes de saber el negocio (`jobs`, `widgets`, `usage_counters`, `stripe_events`) no se abren al rol de la aplicación: se llega a ellas con funciones `security definer` pequeñas y de comportamiento fijo (`claim_jobs(n)`, `resolve_widget(public_key)`, `hit_rate_limit(scope, window, limit)`).

## Consecuencias

- Unas pruebas de aislamiento crean dos negocios y comprueban, en cada tabla y cada endpoint, que el negocio B recibe cero filas y no puede escribir en las del A. Se ejecutan en CI con Postgres real.
- `set local` vive dentro de la transacción, así que funciona con las conexiones compartidas de Neon (PgBouncer en modo transacción).
- Las migraciones se ejecutan con el rol dueño; cada migración da los permisos al rol de la aplicación de forma explícita.

## Alternativas descartadas

- **Un esquema o una base de datos por negocio**: aislamiento fuerte, pero las migraciones se multiplican, y el plan gratuito de Neon limita proyectos y almacenamiento.
- **Filtrar solo en la aplicación**: a un `where` olvidado de una fuga.
