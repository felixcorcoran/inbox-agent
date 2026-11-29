# 0008. Búsqueda con pgvector y citas comprobadas en el servidor

Estado: Aceptada. Fecha: 29/11/2026.

## Contexto

Cada negocio tiene un poco de conocimiento propio: normas, preguntas frecuentes, cuidados después del servicio, dónde aparcar. Las respuestas tienen que usarlo, y el dueño tiene que poder ver de dónde sale cada afirmación antes de aprobar.

## Decisión

- Fragmentos y embeddings en Postgres con **pgvector** (`vector(768)`, HNSW, distancia coseno), en la misma base de datos y bajo la misma RLS que todo lo demás.
- Embeddings de Gemini (`gemini-embedding-001` con 768 dimensiones de salida, a confirmar en el spike S3), con el tipo de tarea indicado para documentos y para consultas.
- Troceado: unos 800 caracteres, por títulos y párrafos, con 100 de solape. Volver a procesar un documento sustituye todos sus fragmentos en una transacción.
- Los datos estructurados (servicios, precios, horario, disponibilidad) **no** se buscan en texto: salen de herramientas que leen tablas. La búsqueda es solo para texto libre.
- El modelo tiene que citar los ids de los fragmentos. El servidor comprueba que cada id citado se recuperó en esa ejecución y que la cita aparece en el fragmento. Los precios y las horas de la respuesta tienen que salir de una herramienta o de un fragmento citado. Si falla una comprobación, el borrador se marca `needs_human` con el motivo.

## Consecuencias

- No hay otra base de datos vectorial que alojar o pagar.
- Es más difícil dar un precio equivocado por unas preguntas frecuentes antiguas, porque los precios salen de la tabla de servicios.
- Las comprobaciones son coincidencias simples de texto y de números: pillan datos inventados, no malas interpretaciones sutiles. Eso lo cubre la aprobación del dueño.

## Alternativas descartadas

- **Base de datos vectorial gestionada (Pinecone y similares)**: otro servicio y otro plan gratuito que vigilar, para unos cientos de fragmentos por negocio.
- **Meter todo el conocimiento en el prompt**: funciona mientras es poco, pero gasta tokens en cada ejecución y no deja nada que citar.
