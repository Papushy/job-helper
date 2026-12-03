<!-- setup-compliance sha256=997e459b94769b8cb3d83dc9d6bfa08fbcf460d7c8185eb6c937ec5f4e71c1b5 -->
# System card

Fecha: 2026-12-01.

## Descripción del sistema

Herramienta local en Python que abre un Chrome controlado por CDP, recoge ofertas de LinkedIn y aplica filtros deterministas. La puntuación con modelo local y el notebook están previstos, no implementados. Se ejecuta en el Mac de la persona; Langfuse y Ollama corren en local.

Fuente: README.md, pyproject.toml, chrome_session.py, entrevista (2026-12-01)

No hay despliegue multiusuario ni servicio remoto: el sistema se ejecuta solo en el Mac de la persona que lo configura (docs/CONSTITUTION.md, «Alcance»).

## Uso previsto y fuera de uso

- **Uso previsto:** recoger y filtrar ofertas de LinkedIn para una persona.
- **Usuarios:** una sola persona, la que configura el proyecto.
- **Fuera de uso:** automatizar el login o cualquier acción en LinkedIn, tomar decisiones sobre personas, usar el perfil real de Chrome.

Fuente: entrevista (2026-12-01), README.md

No hay política de uso compartido: el uso es individual y compartir la herramienta o sus datos locales queda fuera del alcance declarado.

## Modelos y datos

No hay dependencias de IA en el manifiesto hoy. Los datos son ofertas públicas de LinkedIn y el perfil local de la persona (profile.md, ignorado). Langfuse v4.90.0 guarda trazas locales con retención de 30 días. No hay model-card ni data-card: no hay modelo propio ni dataset de entrenamiento.

Desde la issue #18 las ofertas incluyen datos personales de terceros del equipo de contratación; ver docs/dpia.md.

Fuente: pyproject.toml, .gitignore, .env.example, .langfuse/docker-compose.yml; issue #18 (2026-12-02)

El modelo local de Ollama está previsto y no integrado; cuando llegue su issue, se revisa esta ficha junto con ai-act.md, dpia.md y security.md.

## Evaluación

Suite de pytest (305 tests), ruff, import-linter y comprobación manual opcional del primer login. El registro local de trazas con Langfuse (30 días) sirve para revisar el comportamiento, no como prueba de conformidad.

Fuente: README.md, tests/infrastructure/test_chrome_session.py, .env, .env.example

No hay métricas de calidad de la selección de ofertas: la evaluación actual es la suite de tests y la revisión manual de los resultados por la persona.

## Limitaciones y riesgos

Los selectores de LinkedIn pueden cambiar; la cookie puede caducar; la detección de sesión es solo por cookie. Si se añade puntuación, habrá que revisar ai-act.md, dpia.md y security.md.

Fuente: session_policy.py, chrome_session.py, README.md, entrevista (2026-12-01)

La revisión humana de las primeras ejecuciones está pendiente de realizar: el primer login es manual por diseño y la persona revisa las primeras recogidas antes de confiar en los filtros.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
