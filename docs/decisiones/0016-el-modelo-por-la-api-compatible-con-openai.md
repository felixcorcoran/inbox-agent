# 0016. El modelo, por la API compatible con OpenAI; el borrador, como herramienta

Estado: Aceptada. Fecha: 30/11/2026. Precisa [0007](0007-herramientas-sin-framework-de-agentes.md).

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
