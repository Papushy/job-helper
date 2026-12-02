# job-helper

job-helper es una ayuda personal para la búsqueda de empleo. El dominio modela la oferta de LinkedIn, los criterios, el filtro de exclusión, la deduplicación por ID de LinkedIn, el presupuesto de volumen, el cálculo de pausas humanas (`startup_delay`, `between_steps_delay`, `reading_delay`) y la detección de señales de riesgo (`detect_risk`). El `sleep` real vive en infraestructura (`job_helper.infrastructure.browser.sleep`). La aplicación tiene el freno de ejecuciones (`RunBrake`) y sus puertos; el caso de uso diario sigue previsto. El notebook sigue previsto. El paquete Python está en `src/job_helper/`. Las capas y sus fronteras están en `docs/ARCHITECTURE.md`.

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

## Freno de riesgo y log de ejecuciones

`detect_risk`, en `job_helper.domain.risk_signal`, clasifica una página por su URL y su título y devuelve la señal `CAPTCHA`, `UNUSUAL_ACTIVITY` o `SESSION_CLOSED`, o ninguna. Si la página encaja con varias señales, gana la primera en ese orden.

`RunBrake`, en `job_helper.application.run_brake` y creado por `build_run_brake` con el reloj inyectable, controla una ejecución: `start(limits=...)` la rechaza con `RunBlockedError` mientras exista el fichero de bloqueo; `observe(url=..., title=...)` registra la página —la URL guardada no lleva consulta ni fragmento— y, si hay señal, escribe el bloqueo, deja el log y para la ejecución con `RiskDetectedError`; `finish(result=...)` deja el log de la ejecución completada. Cada ejecución terminada deja exactamente un registro. El caso de uso diario conectará el freno en `composition.py`; todavía no está conectado.

El fichero de bloqueo es `data/run-block`, que escribe `FileRunBlocker` (`job_helper.infrastructure.storage.run_block`) con la señal y la fecha en JSON. El bloqueo se decide por la existencia del fichero, sin interpretar su contenido, y no hay desbloqueo automático: ninguna ruta del código lo borra; solo el borrado manual reactiva las ejecuciones.

El log es `data/runs.jsonl`, que escribe `JsonRunLog` (`job_helper.infrastructure.storage.run_log`): una línea JSON por ejecución con `started_at`, `finished_at`, `pages` (cada una con `url` y `visited_at`), `max_searches`, `max_offers_opened`, `max_profiles_visited`, `signal` y `result`; fechas en ISO 8601 UTC y `result` `stopped_by_risk` en la ejecución frenada. El log no recibe cookies, valores del `.env`, datos del perfil de Chrome, datos reales de la búsqueda ni contenido de páginas. `data/` sigue ignorado por git; el log y el fichero de bloqueo se conservan hasta que la persona los borra a mano.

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
