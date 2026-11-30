# 0002. Coste cero: planes gratuitos y ninguna tarjeta

Estado: Aceptada. Fecha: 29/11/2026.

## Contexto

Es un proyecto de portfolio que tiene que seguir en marcha durante meses para que cualquiera lo pruebe. Cualquier factura mensual, por pequeña que sea, es un motivo para apagarlo. Y una demo pública con una tarjeta detrás es un riesgo: un solo visitante que abuse puede generar una factura.

> Nota (30/11/2026): la demo pública usa una clave de Gemini de pago. El plan gratuito permite 15 peticiones por minuto por modelo, y cada respuesta del asistente hace de 3 a 5: con pocos visitantes a la vez, el asistente puede quedarse sin tiempo. El riesgo que señala esta decisión, que un visitante que abuse genere una factura, se acota en la app: `AGENT_RUNS_PER_DAY` (300 por defecto) es un tope de respuestas del asistente al día sumando todos los negocios. Se comprueba antes que el límite de cada negocio, para que un negocio que ya lo ha superado no gaste el tope de los demás. Se recomienda además un presupuesto con alerta en Google Cloud, que avisa pero no corta el gasto. El resto de proveedores sigue en planes gratuitos y sin tarjeta.

## Decisión

Solo planes gratuitos, y **ningún método de pago** en ningún proveedor. Sin tarjeta no pueden cobrar: si se acaba un cupo, el servicio se para o devuelve errores hasta el periodo siguiente.

| Necesidad | Proveedor y plan |
|---|---|
| Alojamiento | Vercel Hobby |
| Base de datos | Neon Free (1 GB, 100 horas de cómputo al mes, pgvector) |
| Modelo y embeddings | Plan gratuito de la API de Gemini |
| Email | Resend Free (100 al día) |
| Cobros | Stripe en modo de prueba |
| CI y tareas programadas | GitHub Actions en un repositorio público |
| Dominio | Subdominio de un dominio que ya se paga |

## Consecuencias

- El diseño trata cada cupo como un estado normal, no como un error: los límites son configuración, quedarse sin cupo tiene su propio resultado y su propio mensaje, y el trabajo se reintenta más tarde ([0012](0012-demo-con-negocios-de-prueba-y-limites.md)).
- Todo lo que mantiene algo despierto gasta cupo (horas de cómputo de Neon, tiempo de funciones de Vercel). Por eso las conexiones SSE son cortas y nada consulta la base de datos si nadie está mirando ([0010](0010-tiempo-real-con-sse-y-sondeo.md)).
- El plan gratuito de Gemini permite a Google usar los datos para mejorar sus productos. La demo solo usa negocios inventados. A un negocio real que lo pruebe se le avisa, o pone su propia clave (el puerto de [0007](0007-herramientas-sin-framework-de-agentes.md) lo permite).
- Las cifras de los planes gratuitos cambian. Se comprueban en cada hito y se apuntan en el diseño; no se dan por supuestas.

## Alternativas descartadas

- **Un VPS pequeño (unos 5 € al mes)**: lo más sencillo de mantener, pero es una factura, y el proyecto pasaría a demostrar administración de servidores en vez del producto.
- **Planes de pago con tope de gasto**: no todos los proveedores tienen tope, y aun así piden tarjeta.
