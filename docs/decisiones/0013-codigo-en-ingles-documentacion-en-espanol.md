# 0013. Código en inglés, documentación en español; pruebas con Postgres real y evaluaciones grabadas

Estado: Aceptada. Fecha: 29/11/2026.

> Nota (30/11/2026): la interfaz se hizo primero solo en español; la versión en inglés está hecha según la [decisión 0018](0018-interfaz-en-dos-idiomas-sin-idioma-en-la-url.md). Las evaluaciones están en `backend/evals/` y se reproducen dentro de las pruebas de la API.

## Contexto

La búsqueda de trabajo es sobre todo en España, pero también en remoto. Lo que se revisa de un repositorio es, por un lado, el código y, por otro, cómo se explican las decisiones. El CV y las webs ya están en español y en inglés, y los demás repositorios tienen la documentación en español.

Las garantías importantes del producto (aislamiento entre negocios, ninguna cita solapada, aprobación idempotente, un agente que no se inventa datos) están en la base de datos y en el comportamiento del modelo, y ninguna de las dos cosas se puede probar con mocks. Cada ejecución contra el modelo real gasta cupo gratuito.

## Decisión

**Idiomas**

- **Código en inglés**: nombres, comentarios, mensajes de commit, mensajes de error de la API. Es la convención en casi cualquier equipo, también en España.
- **Documentación en español**: este diseño, las decisiones y el README, con un `README.en.md` en inglés al lado.
- **Interfaz en español y en inglés.**

**Pruebas**

- **Unitarias** (pytest) para el dominio puro: disponibilidad, troceado y comprobaciones de la salida.
- **De integración con Postgres real** con pgvector (contenedor `pgvector/pgvector` en CI, misma versión principal que Neon): aislamiento RLS, restricción de exclusión, cola con concurrencia e idempotencia de la aprobación. La base de datos no se simula.
- **Contrato**: CI vuelve a generar el OpenAPI y el cliente TypeScript y falla si hay diferencias.
- **De principio a fin** con Playwright y el modelo falso, más accesibilidad con axe.
- **Evaluaciones**: escenarios escritos sobre el negocio de demo, cada uno con lo que se espera de herramientas, datos y acciones, por ejemplo «no puede dar precio de un servicio que no lo tiene» o «tiene que proponer el jueves a las 10:00 para un corte de 45 minutos». En cada pull request se pasan contra respuestas del modelo **grabadas** (sin gastar cupo). Cada semana, y a mano desde GitHub Actions, contra el modelo real, y el informe se guarda como artefacto. Un escenario que pasaba y deja de pasar rompe la build.
- Herramientas de Python: `uv`, `ruff` y `mypy --strict` en `backend/inbox_api`. TypeScript: `strict`, ESLint y Prettier.

## Consecuencias

- La documentación casa con el resto de repositorios y con el idioma en el que se va a explicar en una entrevista; quien no lee español tiene el README en inglés y el código.
- CI es más lento que con mocks (un contenedor de Postgres), a cambio de pruebas que fallan cuando se rompen las garantías.
- Las grabaciones hay que renovarlas cuando cambian los prompts o las herramientas; lo hace un script, y el diff se revisa como el código.

## Alternativas descartadas

- **Todo en inglés, también la documentación**: rompe con el resto de repositorios, y la búsqueda es sobre todo en España.
- **Código en español**: natural para clientes de aquí, pero no es como se trabaja en un equipo, y es una barrera para quien revisa desde fuera.
- **SQLite o mocks en las pruebas**: no hay RLS, ni restricciones de exclusión, ni pgvector.
- **Evaluaciones solo contra el modelo real**: gastarían el cupo de la demo y fallarían por azar en CI.
