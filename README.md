# inbox-agent (nombre provisional)

[Read in English](README.en.md)

Una recepción con IA para pequeños negocios. Los clientes escriben desde un chat en la web del negocio. Un agente prepara la respuesta con los datos del propio negocio (servicios, precios, horario, disponibilidad, preguntas frecuentes) y propone acciones, como una cita. **Nada llega al cliente, ni se reserva nada, hasta que una persona lo aprueba.**

Estado: diseño. Aún no hay código.

- [Diseño](docs/diseno.md): alcance, arquitectura, flujos, modelo de datos, API, agente, seguridad, límites, pruebas e hitos
- [Decisiones de arquitectura](docs/decisiones/README.md)

El código, sus comentarios y los commits van en inglés; la documentación, en español; la interfaz, en los dos idiomas ([decisión 0013](docs/decisiones/0013-codigo-en-ingles-documentacion-en-espanol.md)).

## Tres reglas que lo condicionan todo

1. **No cuesta nada tenerlo en marcha.** Solo planes gratuitos y ninguna tarjeta en ningún proveedor, así que nadie puede cobrar. Si se acaba un cupo, la función se para con un aviso claro; nunca factura. Ver [decisión 0002](docs/decisiones/0002-coste-cero-sin-tarjeta.md).
2. **Cualquiera lo prueba en 30 segundos** sin registrarse: `/demo` abre un negocio de prueba con el chat del cliente y la bandeja del dueño, uno al lado del otro.
3. **La IA propone, una persona decide.** Las herramientas que puede usar el modelo no cambian nada; lo que cambia algo es la aprobación. Ver [decisión 0006](docs/decisiones/0006-la-ia-propone-una-persona-aprueba.md).

## Stack

| Capa | Elección |
|---|---|
| Web | Next.js (App Router), React, TypeScript, TanStack Query, Tailwind CSS |
| API y agente | Python, FastAPI, Pydantic v2, SQLAlchemy Core, Alembic |
| Datos | PostgreSQL en Neon con pgvector y seguridad a nivel de fila (RLS) |
| IA | Gemini (plan gratuito) detrás de un puerto; se pueden añadir Claude u OpenAI |
| Acceso | Better Auth en Next.js; FastAPI comprueba los JWT con JWKS |
| Email / cobros | Resend (gratuito) / Stripe en modo de prueba |
| Alojamiento / CI | Un proyecto de Vercel Hobby / GitHub Actions |
