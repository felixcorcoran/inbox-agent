# 0001. Next.js y FastAPI en un solo proyecto de Vercel

Estado: Aceptada (spike S2 confirmado el 29/11/2026: la reescritura a la función Python funciona en Vercel y `/api/v1/healthz` responde con la base de datos de Neon). Fecha: 29/11/2026.

## Contexto

El producto necesita un frontend en React y un backend en Python. Tiene que costar cero ([0002](0002-coste-cero-sin-tarjeta.md)) y responder rápido a la primera visita del día, porque suele ser alguien de selección que no va a esperar.

Los alojamientos gratuitos para un servidor Python que se queda encendido lo duermen cuando no hay uso, y tarda decenas de segundos en despertar. Vercel ejecuta Python (ASGI) como funciones en el plan Hobby, detecta FastAPI sin configuración y permite hasta 300 s por petición.

## Decisión

Un repositorio y un proyecto de Vercel: Next.js en la raíz, la app de FastAPI expuesta en `api/index.py` y una reescritura de `/api/v1/:path*` hacia ella. Mismo dominio, así que el panel no necesita CORS, y un solo despliegue por commit, con despliegues de vista previa para cada pull request.

## Consecuencias

- No hay ningún proceso encendido todo el tiempo: ni WebSockets, ni estado en memoria, ni bucle de trabajos. De aquí salen [0009](0009-postgres-como-cola-de-trabajos.md) y [0010](0010-tiempo-real-con-sse-y-sondeo.md).
- El arranque en frío de Python importa: pocas dependencias (sin LangChain, sin NumPy al importar).
- Frontend y API se despliegan juntos, así que nunca conviven versiones que no casan.
- Vercel Hobby es para uso no comercial. Vale para un portfolio y para pilotos gratuitos; cobrar a clientes obligaría a pasar a un plan de pago o a otro alojamiento. La app de FastAPI es una app ASGI normal con un Dockerfile que CI mantiene funcionando, así que se puede mover.

## Alternativas descartadas

- **FastAPI en Render, Koyeb o Hugging Face Spaces (gratis)**: el servidor se duerme y la primera petición tarda de 30 a 60 s.
- **Google Cloud Run**: plan gratuito generoso, pero pide una cuenta de facturación con tarjeta, y [0002](0002-coste-cero-sin-tarjeta.md) lo descarta.
- **Todo en Next.js (TypeScript)**: más sencillo, pero el proyecto existe en parte para demostrar Python.
