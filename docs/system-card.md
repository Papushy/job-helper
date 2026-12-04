<!-- setup-compliance sha256=997e459b94769b8cb3d83dc9d6bfa08fbcf460d7c8185eb6c937ec5f4e71c1b5 -->
# System card

Fecha: 2026-12-01 · Revisión: 2026-12-03.

## Descripción del sistema

Herramienta local en Python que abre un Chrome controlado por CDP, recoge ofertas de LinkedIn, aplica filtros deterministas y puntúa cada oferta con seis subpuntuaciones, sin modelos. Genera una lista diaria de hasta cinco ofertas y guarda una memoria semántica con Mem0, que usa la API de OpenCode para los embeddings; el chat queda configurado, pero el guardado no lo llama. El notebook está previsto, no implementado. Se ejecuta en el Mac de la persona; Langfuse y el Qdrant de la memoria corren en local.

Fuente: README.md, pyproject.toml, chrome_session.py, entrevista (2026-12-01)

No hay despliegue multiusuario ni servicio remoto: el sistema se ejecuta solo en el Mac de la persona que lo configura (docs/CONSTITUTION.md, «Alcance»).

## Uso previsto y fuera de uso

- **Uso previsto:** recoger, filtrar y puntuar ofertas de LinkedIn para una persona, con una lista diaria de hasta cinco.
- **Usuarios:** una sola persona, la que configura el proyecto.
- **Fuera de uso:** automatizar el login o cualquier acción en LinkedIn, tomar decisiones sobre personas, usar el perfil real de Chrome, usar datos reales con la API de OpenCode antes de verificar el contrato de encargo (CL-02).

Fuente: entrevista (2026-12-01), README.md

No hay política de uso compartido: el uso es individual y compartir la herramienta o sus datos locales queda fuera del alcance declarado.

## Modelos y datos

Modelos: el chat y los embeddings de la memoria usan la API de OpenCode. Por defecto, el chat es `opencode-go/hy4-flash` (`OPENCODE_CHAT_MODEL`) y los embeddings son `text-embedding-3-small`. La puntuación no usa modelos. El modelo local de Ollama que estaba previsto no se integró.

Datos: ofertas públicas de LinkedIn; el perfil local de la persona (profile.md, ignorado); el título y la descripción de cada oferta evaluada, que se envían a la API de OpenCode; el ID, la empresa, la URL y el total, como metadatos locales. El texto original del perfil y de cada oferta evaluada, con sus metadatos, se guarda 30 días en Qdrant y en el historial de Mem0, dentro de `data/`; el chat no lo recibe al guardar (`infer=False`); el ID de LinkedIn, el estado de cada oferta (visto, rechazado o aplicado) y la fecha de marcado en UTC, guardados en `data/offer-state.sqlite`; la shortlist escribe solo `visto`. `rechazado` y `aplicado` los escribe el adaptador `SqliteOfferStateStore` al llamar a `mark_rejected` o `mark_applied`; hoy no hay CLI ni notebook que invoque esos atajos. Langfuse v4.90.0 guarda trazas locales con retención de 30 días. No hay model-card ni data-card: no hay modelo propio ni dataset de entrenamiento.

Desde la issue #18 las ofertas incluyen datos personales de terceros del equipo de contratación; ver docs/dpia.md.

Fuente: pyproject.toml, .gitignore, .env.example, .langfuse/docker-compose.yml, src/job_helper/infrastructure/ai/semantic_memory.py, src/job_helper/infrastructure/ai/offer_state.py, src/job_helper/application/offer_state_store.py, src/job_helper/domain/fit_score.py; issue #18 (2026-12-02); issue #20 (2026-12-03)

Cambiar `OPENCODE_CHAT_MODEL` o el encargado de la API obliga a revisar esta ficha junto con ai-act.md, dpia.md y security.md.

## Evaluación

Suite de pytest, ruff, import-linter y comprobación manual opcional del primer login. Las pruebas de la shortlist usan dobles y datos ficticios: no llaman a la API de OpenCode, a Qdrant real ni a LinkedIn. El registro local de trazas con Langfuse (30 días) sirve para revisar el comportamiento, no como prueba de conformidad.

Fuente: README.md, tests/infrastructure/test_chrome_session.py, tests/infrastructure/test_semantic_memory.py, .env, .env.example

No hay métricas de calidad de la selección de ofertas: la evaluación actual es la suite de tests y la revisión manual de los resultados por la persona.

## Limitaciones y riesgos

Los selectores de LinkedIn pueden cambiar; la cookie puede caducar; la detección de sesión es solo por cookie. La puntuación suma las señales de confianza tal como se configuran: `recruitment_agency_or_consultancy` y `repost` suman confianza aunque pueden indicar lo contrario. Esa regla se revisa con datos reales. Cambiar los pesos o las reglas de la rúbrica cambia la lista.

Fuente: session_policy.py, chrome_session.py, README.md, entrevista (2026-12-01); issue #20: fit_score.py, shortlist.py (2026-12-03)

La revisión humana de las primeras ejecuciones está pendiente de realizar: el primer login es manual por diseño y la persona revisa las primeras recogidas antes de confiar en los filtros.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
