# 0018. Interfaz en español y en inglés, sin el idioma en la URL

Estado: Aceptada. Fecha: 30/11/2026. Cumple lo que pedía [0013](0013-codigo-en-ingles-documentacion-en-espanol.md).

## Contexto

La decisión 0013 pedía la interfaz en español y en inglés, y se hizo primero solo en español. Quien revisa el proyecto desde fuera de España tiene que poder usarlo en inglés, y el cliente que escribe desde el chat de un negocio puede no hablar español.

Next.js 16 con `cacheComponents` prerrenderiza las páginas. Leer una cookie en el layout raíz las haría todas dinámicas.

## Decisión

- **El idioma no va en la URL.** Las direcciones siguen siendo `/registro`, `/app/…`, `/w/…` en los dos idiomas. Todas las páginas cuelgan de un segmento oculto `app/[lang]`, y el *proxy* (`proxy.ts`) reescribe cada petición a `/es/…` o `/en/…` sin cambiar la dirección.
- **El proxy elige el idioma**: primero la cookie `lang`; si no hay, el primer idioma de `Accept-Language` que sea español o inglés; si no, español. Un enlace con prefijo (`/en/demo`) guarda la cookie y redirige a la dirección sin prefijo, para poder compartir la demo en inglés.
- **Cada página se prerrenderiza en los dos idiomas** (`generateStaticParams` en el layout raíz) y el idioma se lee con `next/root-params`. Las respuestas llevan `Vary: Cookie, Accept-Language`.
- **Los textos viven al lado de su componente**, con `defineCopy({ es: {…}, en: {…} })`. El español fija la forma y el inglés tiene que coincidir: si falta un texto en un idioma, no compila. Los mensajes de error de la API, los días de la semana y los formatos de precio y fecha (`es-ES` y `en-GB`: euros, reloj de 24 horas) están en `lib/`.
- **El chat del cliente sigue al navegador del cliente**, no al idioma del negocio. El asistente ya contesta en el idioma del cliente.
- **Los emails de Better Auth** (confirmar el email, cambiar la contraseña) salen en el idioma de la petición.

## Consecuencias

- Cambiar de idioma es un botón en la cabecera que guarda la cookie y recarga la página.
- Lo que escribe el negocio no se traduce: los servicios, las notas y los datos de la peluquería de la demo siguen en español. La portada y la barra de la demo lo avisan.
- Los emails que manda la API (avisos de mensajes nuevos) siguen en español.

## Alternativas descartadas

- **`/en/…` en la URL**: duplica las direcciones, rompe los enlaces que ya existen (invitaciones, chat) y obliga a llevar el prefijo en cada enlace.
- **Leer la cookie en el layout raíz**: todas las páginas pasarían a ser dinámicas.
- **Una librería de i18n (next-intl y similares)**: para dos idiomas y unos 400 textos, un objeto tipado por componente basta y no añade dependencias.
- **Un diccionario central con claves**: los textos quedan lejos de donde se usan y es fácil dejar claves huérfanas.
