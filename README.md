# job-helper

job-helper es una ayuda personal para la búsqueda de empleo. El dominio modela la oferta de LinkedIn, los criterios, el filtro de exclusión, la deduplicación por ID de LinkedIn, el presupuesto de volumen y el cálculo de pausas humanas (`startup_delay`, `between_steps_delay`, `reading_delay`). El `sleep` real vive en infraestructura (`job_helper.infrastructure.browser.sleep`). La aplicación sigue sin casos de uso. El notebook sigue previsto. El paquete Python está en `src/job_helper/`. Las capas y sus fronteras están en `docs/ARCHITECTURE.md`.

El objetivo es una lista diaria con las cinco ofertas de LinkedIn que mejor encajan con el perfil de la persona: un Chrome controlado desde el código por CDP, un modelo local de Ollama en Docker a través de LangChain y LangGraph, y un notebook de Jupyter como interfaz. Coste cero. La sesión de Chrome ya existe; el modelo de IA y el notebook llegan en issues posteriores.

## Perfil y criterios

El repositorio solo guarda las plantillas con datos ficticios: `profile.example.md` y `criteria.example.yaml`, en la raíz. Copia cada plantilla al fichero real y rellénalo en local:

```bash
cp profile.example.md profile.md
cp criteria.example.yaml criteria.yaml
```

`.gitignore` deja fuera `profile.md` y `criteria.yaml`. Los ficheros reales no se suben.

`load_criteria`, en `job_helper.infrastructure.storage.criteria`, lee un YAML y devuelve `Criteria`. La ruta por defecto es `criteria.yaml` en el directorio de trabajo. En cada búsqueda, `modality` (un texto o una lista) pasa a `Search.modalities`. `accepted_languages` es una clave de primer nivel. `exclusions.required_languages` se guarda en el modelo y no alimenta los idiomas aceptados. Un fichero ausente o inválido lanza `CriteriaLoadError`, con la ruta y el campo. PyYAML está en las dependencias de ejecución, con el pin `pyyaml==6.0.4`.

`criteria.example.yaml` trae `accepted_languages` en el primer nivel: `español` e `inglés`. La primera búsqueda tiene `modality` con el texto `remote`. La segunda tiene `modality` en lista: `remote` y `hybrid`. `preferences.modality` es `remote`. `exclusions.required_languages` está vacío.

Quien ya tiene un `criteria.yaml` local añade `accepted_languages` para que el cargador lo acepte.

## Chrome y sesión de LinkedIn

`ChromeSession`, en `job_helper.infrastructure.browser.chrome_session`, controla desde el código un Chrome, sin navegar a LinkedIn: arranca Chrome como proceso normal con el perfil dedicado `.job-helper/chrome-profile`, elige un puerto libre en `127.0.0.1`, lo escribe en un fichero dentro de `data/` y conecta con `connect_over_cdp` de Playwright. No toca el perfil real de Chrome de la persona. `.gitignore` deja fuera el perfil y `data/`: son ficheros locales que no se suben.

La sesión de LinkedIn se detecta por la cookie `li_at`: `connect()` comprueba que existe y que el navegador no está en modo automatización (`navigator.webdriver`); si falta la cookie, el error pide usar el modo «primer login». `first_login()` abre Chrome visible con el mismo perfil y termina cuando la persona lo cierra tras iniciar sesión a mano. El código no teclea credenciales ni automatiza acciones en LinkedIn (mensajes, conexiones, candidaturas).

Al terminar, `close()` cierra la conexión CDP, termina Chrome y borra el fichero del puerto; es idempotente y sirve también cuando la conexión falla. El puerto de depuración escucha solo en `127.0.0.1` y solo está abierto mientras corre la sesión.

## Requisitos

- uv
- Python 3.13, fijado en `.python-version`. `uv sync` usa un Python 3.13 gestionado por uv.
- Docker, para el modelo de Ollama previsto
- Chrome, para la sesión controlada por CDP

## Comandos

Instalar las dependencias:

```bash
uv sync
```

Tests:

```bash
uv run pytest
```

Linter:

```bash
uv run ruff check
```

Formato:

```bash
uv run ruff format --check
```

Fronteras de importación:

```bash
uv run lint-imports
```
