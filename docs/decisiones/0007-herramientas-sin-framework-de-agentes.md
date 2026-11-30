# 0007. Herramientas sin framework de agentes, detrás de un puerto

Estado: Aceptada, precisada por [0016](0016-el-modelo-por-la-api-compatible-con-openai.md). Fecha: 29/11/2026.

## Contexto

El agente es un bucle corto: llamar al modelo con cuatro herramientas, ejecutar las que pida, repetir como mucho cuatro veces y devolver una salida estructurada. Los frameworks (LangChain, LlamaIndex, SDK de agentes) traen muchas dependencias, hacen más lento el arranque de Python en serverless ([0001](0001-nextjs-y-fastapi-en-un-proyecto-de-vercel.md)) y esconden justo lo que quiere ver quien revisa el código: el prompt, los esquemas de las herramientas y cuándo se para.

## Decisión

- El bucle es código propio (unas 200 líneas) en `backend/inbox_api/agent/`.
- Un **puerto del modelo**: `generate(messages, tools, response_schema) -> ModelTurn` y `embed(texts) -> list[vector]`. La versión 1 tiene un **adaptador de Gemini** (SDK oficial `google-genai`) y un **adaptador falso** para las pruebas, que reproduce turnos escritos de antemano.
- Las herramientas son funciones Python normales con modelos Pydantic para sus argumentos; sus esquemas JSON salen de esos modelos. El negocio sale del contexto de la ejecución, nunca de los argumentos del modelo.
- Paradas fijas: 4 rondas de herramientas, 30 s y un presupuesto de tokens por ejecución. Al pararse, la ejecución acaba en `needs_human` con el motivo.
- Los nombres de modelo y los límites son configuración.

## Consecuencias

- El agente entero se lee de una sentada y se prueba sin red.
- Añadir Claude u OpenAI es un adaptador más; un negocio podría poner su propia clave.
- El bucle lo mantenemos nosotros, incluidos los reintentos ante 429 y 5xx (espera exponencial, como mucho 2 reintentos y nunca más allá del tiempo de la ejecución).

## Alternativas descartadas

- **LangChain / LangGraph**: mucho peso para un bucle de cuatro herramientas, y lentos de importar.
- **Llamada automática a funciones del SDK del proveedor**: cómoda, pero esconde los pasos que guardamos en `agent_runs` y enseñamos en el panel «¿Por qué?».
