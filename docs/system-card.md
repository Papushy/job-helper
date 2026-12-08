# System card

Fecha: 2026-12-01 · Revisión: 2026-12-04 · Actualización descriptiva: 2026-12-08.

## Descripción del sistema

Herramienta local en Python que se conecta por CDP al Chrome que la persona abre con el script `open_chrome`, recoge ofertas de LinkedIn, aplica filtros deterministas y puntúa cada oferta con seis subpuntuaciones, sin modelos. Genera una lista diaria de hasta cinco ofertas y puede guardar una memoria semántica con Mem0, opcional y activada por `OPENCODE_API_KEY`, que usa la API de OpenCode para los embeddings; Mem0 se llama sin inferencia. Se lista desde un notebook de Jupyter local o desde un script que usa la composición de `job_helper.bootstrap`. Se ejecuta en el equipo de la persona, con Windows o macOS; el Qdrant de la memoria y Langfuse, ambos opcionales, corren en local.

No hay despliegue multiusuario ni servicio remoto: el sistema se ejecuta solo en el equipo de la persona que lo configura (`docs/CONSTITUTION.md`, «Alcance»).

## Uso previsto y fuera de uso

- **Uso previsto:** recoger, filtrar y puntuar ofertas de LinkedIn para una persona, con una lista diaria de hasta cinco. La recolección escribe la consulta en la caja de búsqueda y la ubicación en la caja del filtro de ubicación, y hace clic en los filtros de ubicación y fecha.
- **Usuarios:** una sola persona, la que configura el proyecto. No hay política de uso compartido: compartir la herramienta o sus datos locales queda fuera del alcance declarado.
- **Fuera de uso:** automatizar el login, hacer clic en resultados de LinkedIn o escribir en cualquier campo distinto de la caja de búsqueda y la caja de ubicación del filtro, tomar decisiones sobre personas, usar el perfil real de Chrome, usar la memoria semántica con datos reales antes de verificar el contrato de encargo.

## Modelos y datos

Modelos: con la memoria activada, los embeddings usan la API de OpenCode y son `text-embedding-3-small`. `OPENCODE_CHAT_MODEL` sigue como variable de configuración, con `opencode-go/hy4-flash` por defecto; la memoria se llama sin inferencia. La puntuación no usa modelos. El modelo local de Ollama que estaba previsto no se integró.

Datos: ofertas públicas de LinkedIn; el perfil local de la persona (`profile.md`, ignorado); el título y la descripción de cada oferta evaluada, que con la memoria activada se envían a la API de OpenCode, con el ID, la empresa, la URL y el total como metadatos locales. El detalle de qué se guarda, dónde y durante cuánto tiempo está en el README, sección «Datos locales y borrado», y en `docs/dpia.md`. Langfuse es opcional; si se activa, guarda trazas locales con retención de 30 días. No hay model-card ni data-card: no hay modelo propio ni dataset de entrenamiento.

El contacto de contratación de las ofertas incluye datos personales de terceros; el tratamiento y el aviso están en `docs/dpia.md` y en el README.

Cambiar `OPENCODE_CHAT_MODEL` o el encargado de la API obliga a revisar esta ficha junto con `docs/ai-act.md`, `docs/dpia.md` y `docs/security.md`.

## Evaluación

Suite de pytest, ruff, import-linter y comprobación manual opcional del primer login. Las pruebas de la shortlist usan dobles y datos ficticios: no llaman a la API de OpenCode, a Qdrant real ni a LinkedIn. El registro local de trazas con Langfuse (30 días), si se activa, sirve para revisar el comportamiento, no como prueba de conformidad.

No hay métricas de calidad de la selección de ofertas: la evaluación actual es la suite de tests y la revisión manual de los resultados por la persona.

## Limitaciones y riesgos

Los selectores de LinkedIn pueden cambiar; la cookie puede caducar; la detección de sesión es solo por cookie. La puntuación suma las señales de confianza tal como se configuran: `recruitment_agency_or_consultancy` y `repost` suman confianza aunque pueden indicar lo contrario. Esa regla se revisa con datos reales. Cambiar los pesos o las reglas de la rúbrica cambia la lista.

La revisión humana de las primeras ejecuciones está pendiente de realizar: el primer login es manual por diseño y la persona revisa las primeras recogidas antes de confiar en los filtros.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.

Fuente: `pyproject.toml`, `.gitignore`, `.env.example`, `.langfuse/docker-compose.yml`, `src/job_helper/infrastructure/ai/semantic_memory.py`, `src/job_helper/bootstrap/daily_shortlist.py`, `src/job_helper/infrastructure/ai/offer_state.py`, `src/job_helper/application/offer_state_store.py`, `src/job_helper/domain/fit_score.py`, `src/job_helper/domain/session_policy.py`, `src/job_helper/infrastructure/browser/chrome_session.py`, `tests/infrastructure/test_chrome_session.py`, `tests/infrastructure/test_semantic_memory.py`, `README.md`, entrevista (2026-12-01).
