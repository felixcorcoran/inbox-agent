# 0016. El modelo, por la API compatible con OpenAI; el borrador, como herramienta

Estado: Aceptada. Fecha: 30/11/2026. Precisa [0007](0007-herramientas-sin-framework-de-agentes.md).

> Nota (30/11/2026), para gastar menos tokens: cada vuelta con el modelo reenvía las instrucciones, las herramientas y lo que va de conversación, así que lo que más cuesta es el número de vueltas. Los servicios ya no son una herramienta: van al final de las instrucciones (y cuentan como datos del negocio para comprobar precios). El resultado de `check_availability` es más corto (horas locales agrupadas por día), y las instrucciones piden llamar a la vez a las herramientas que no dependen entre sí. Después, para que las preguntas que solo usan las notas no pagaran la lista de servicios: el modelo ve ids cortos (`s1`, `n1`) en vez de UUID, que cuestan unos veinte tokens cada uno y se reenvían en cada vuelta (las citas se guardan con el id real); la persona se pide por nombre; y el esquema de las herramientas se envía sin títulos, definiciones anidadas ni límites de longitud, que Pydantic sigue comprobando. Las 11 evaluaciones, grabadas otra vez con Gemini, siguen pasando y gastan un 39 % menos en total (47.649 → 29.040 tokens): un 53 % menos en preguntas de precio, un 42 % menos al proponer cita y lo mismo que al principio (un 2 % más) en las preguntas que solo usan las notas. Además, `gemini-3.5-flash` (el último de la lista) «piensa» y factura esos tokens como salida sin desglosarlos: ahora se cuentan.

> Nota (01/12/2026), sobre el idioma: con los datos del negocio en español, el modelo contestaba en español a un cliente que escribía en inglés, y a veces copiaba en la respuesta el id de una nota («(n1)»). Ahora el código detecta si el último mensaje está en español o en inglés y se lo dice al modelo al final de las instrucciones; `submit_draft` pide el idioma del cliente antes que la respuesta; y los ids internos que se cuelen se quitan antes de guardar el borrador. Hay un escenario nuevo, un cliente que escribe en inglés (12 en total). Un servicio que no se ofrece se contesta, no se manda a una persona; un intento de sacar las instrucciones puede ir a una persona, que también es una respuesta segura. Con la línea del idioma, las 11 evaluaciones originales gastan 35.323 tokens: un 26 % menos que al principio (antes del cambio de idioma era un 39 %). Parte de la diferencia es variación del modelo: en la petición de citas gratis, esta vez propuso una cita completa.

## Contexto

La decisión 0007 dejaba el modelo detrás de un puerto y hablaba de un adaptador de Gemini con su SDK oficial. Al construirlo (spike S3) salieron tres cosas:

- Gemini ofrece un endpoint compatible con la API de OpenAI (`/v1beta/openai`), con herramientas y embeddings, y la clave va en `Authorization: Bearer`.
- Combinar herramientas con salida JSON estructurada en la misma llamada no es fiable en todos los modelos.
- En las pruebas, los modelos *flash* daban 503 por demanda mientras los *flash-lite* respondían.

## Decisión

- **Un solo adaptador, HTTP plano contra la API compatible con OpenAI** (`backend/inbox_api/agent/openai_compat.py`), sin SDK. Funciona con Gemini por defecto y con cualquier proveedor compatible cambiando `LLM_BASE_URL` y `LLM_API_KEY`.
- **Una lista de modelos que se prueban en orden** (`LLM_MODELS`): un 503 o un 404 pasa al siguiente; un 429 es cupo agotado y para del todo.
- **El borrador final es una herramienta más, `submit_draft`**, con sus campos validados por Pydantic, en vez de pedir JSON al modelo. Así toda la conversación con el modelo es de herramientas, que es lo que mejor soportan todos los proveedores.
- Lo que el proveedor devuelve junto a una llamada a herramienta (la «firma de pensamiento» de Gemini) se reenvía tal cual en el turno siguiente.
- **`LLM_FAKE=true`** activa un recepcionista con guion (`agent/fake.py`) que usa las herramientas de verdad. Lo usan las pruebas de punta a punta y sirve para desarrollar sin clave.

## Consecuencias

- Cambiar de proveedor es configuración, no código; una prueba con `httpx.MockTransport` fija el formato.
- Las diferencias entre proveedores se tratan en un solo sitio (por ejemplo, los embeddings de Gemini no traen el campo `index` de OpenAI).
- Si un modelo no llama nunca a `submit_draft`, su texto se guarda igualmente como borrador, marcado para que lo revise una persona.

## Alternativas descartadas

- **SDK de Gemini**: más dependencias en el arranque en frío y atado a un proveedor.
- **Salida JSON (`response_format`) para el borrador**: no siempre se puede combinar con herramientas en la misma llamada.
