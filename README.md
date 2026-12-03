# job-helper

job-helper es una ayuda personal para la búsqueda de empleo. El dominio modela la oferta de LinkedIn, los criterios, el filtro de exclusión, la deduplicación por ID de LinkedIn, el presupuesto de volumen con límites duros, la construcción de URLs de búsqueda de LinkedIn (`build_search_url`), la extracción de tarjetas de oferta desde HTML (`extract_job_cards`), la extracción del detalle de oferta (`extract_offer_detail`), el cálculo de pausas humanas (`startup_delay`, `between_steps_delay`, `reading_delay`) y la detección de señales de riesgo (`detect_risk`), la puntuación determinista de cada oferta (`score_offer`) y la selección de la shortlist (`select_shortlist`). El `sleep` real vive en infraestructura (`job_helper.infrastructure.browser.sleep`), junto con la sesión de Chrome (`ChromeSession`) y la recolección de solo lectura (`LinkedInJobSearch`). La aplicación tiene el freno de ejecuciones (`RunBrake`) y sus puertos, incluido `OfferSource`, y el caso de uso diario `build_daily_shortlist`. El notebook sigue previsto. El paquete Python está en `src/job_helper/`. Las capas y sus fronteras están en `docs/ARCHITECTURE.md`.

El objetivo es una lista diaria con las cinco ofertas de LinkedIn que mejor encajan con el perfil de la persona: un Chrome controlado desde el código por CDP, una puntuación determinista de cada oferta, una memoria semántica con Mem0 y un notebook de Jupyter como interfaz. La memoria usa la API de OpenCode para los embeddings; el chat queda configurado, pero el guardado no lo llama. Esa API sustituye al modelo local de Ollama que estaba previsto, así que el coste deja de ser cero en esas partes. La sesión de Chrome, la recolección de solo lectura de ofertas y la shortlist diaria ya existen en el código; el notebook llega en una issue posterior.

## Perfil y criterios

El repositorio solo guarda las plantillas con datos ficticios: `profile.example.md` y `criteria.example.yaml`, en la raíz. Copia cada plantilla al fichero real y rellénalo en local:

```bash
cp profile.example.md profile.md
cp criteria.example.yaml criteria.yaml
```

`.gitignore` deja fuera `profile.md` y `criteria.yaml`. Los ficheros reales no se suben.

`load_criteria`, en `job_helper.infrastructure.storage.criteria`, lee un YAML y devuelve `Criteria`. La ruta por defecto es `criteria.yaml` en el directorio de trabajo. En cada búsqueda, `modality` (un texto o una lista) pasa a `Search.modalities`. `accepted_languages` es una clave de primer nivel. `exclusions.required_languages` se guarda en el modelo y no alimenta los idiomas aceptados. Un fichero ausente o inválido lanza `CriteriaLoadError`, con la ruta y el campo. PyYAML está en las dependencias de ejecución, con el pin `pyyaml==6.0.4`.

`criteria.example.yaml` trae `accepted_languages` en el primer nivel: `español` e `inglés`. La primera búsqueda tiene `modality` con el texto `remote`. La segunda tiene `modality` en lista: `remote` y `hybrid`. `preferences.modality` es `remote`. `preferences.desired_seniority` es `mid`. `exclusions.required_languages` está vacío.

`preferences.desired_seniority` es obligatorio: `junior`, `mid` o `senior`. Un `criteria.yaml` sin ese campo no carga y `load_criteria` lanza `CriteriaLoadError` con el nombre del campo.

Quien ya tiene un `criteria.yaml` local añade `accepted_languages` y `preferences.desired_seniority` para que el cargador lo acepte. `FileCriteriaSource`, en el mismo módulo, es el adaptador que la shortlist usa para leerlo.

`FileProfileSource`, en `job_helper.infrastructure.storage.profile`, lee `profile.md` en UTF-8. Un fichero ausente, ilegible o vacío lanza `ProfileLoadError`, con la ruta y la causa.

## Chrome y sesión de LinkedIn

`ChromeSession`, en `job_helper.infrastructure.browser.chrome_session`, controla desde el código un Chrome, sin navegar a LinkedIn: arranca Chrome como proceso normal con el perfil dedicado `.job-helper/chrome-profile`, elige un puerto libre en `127.0.0.1`, lo escribe en un fichero dentro de `data/` y conecta con `connect_over_cdp` de Playwright. No toca el perfil real de Chrome de la persona. `.gitignore` deja fuera el perfil y `data/`: son ficheros locales que no se suben.

La sesión de LinkedIn se detecta por la cookie `li_at`: `connect()` comprueba que existe y que el navegador no está en modo automatización (`navigator.webdriver`); si falta la cookie, el error pide usar el modo «primer login». `first_login()` abre Chrome visible con el mismo perfil y termina cuando la persona lo cierra tras iniciar sesión a mano. El código no teclea credenciales ni automatiza acciones en LinkedIn (mensajes, conexiones, candidaturas).

Al terminar, `close()` cierra la conexión CDP, termina Chrome y borra el fichero del puerto; es idempotente y sirve también cuando la conexión falla. El puerto de depuración escucha solo en `127.0.0.1` y solo está abierto mientras corre la sesión. `new_page()` abre una página nueva de Playwright en la sesión conectada; sin sesión conectada lanza `BrowserSessionError`. El puerto `BrowserSession` no cambia.

## Recolección de ofertas

`build_search_url` y `build_search_urls`, en `job_helper.domain.search_url`, construyen las URLs de búsqueda de LinkedIn desde `Criteria`, sin teclear en la página: base `https://www.linkedin.com/jobs/search/` y parámetros en orden fijo `keywords` (`Search.roles` unidos con ` OR `), `location` (`Search.locations` unidos con ` OR `), `f_TPR` (`posted_within`, sin el prefijo `f_TPR=` si viene incluido; p. ej. `f_TPR=r86400`, últimas 24 h) y `f_WT` (`modalities` con los códigos de LinkedIn `1` onsite, `2` remote, `3` hybrid, unidos por comas; `unknown` no aporta código). Los parámetros vacíos se omiten y los valores salen codificados. Hay una URL por búsqueda, en orden y sin duplicados exactos. `accepted_languages` no añade parámetro: los idiomas se siguen respetando aguas abajo con `exclude_offer`. `limits` no entra en la URL: los topes se aplican al ejecutar.

`extract_job_cards`, en `job_helper.domain.job_card`, extrae del HTML la tarjeta mínima solo con la biblioteca estándar: `linkedin_id` desde el enlace `/jobs/view/<id>` (el id llega hasta `/`, `?` o `#`), `title`, `company` y `location`. Una tarjeta es un `li`, `article`, `div` o `section` que contiene un enlace `/jobs/view/<id>`, el más interno; la extracción reconoce el enlace y el texto visible en vez de clases CSS de LinkedIn, e ignora `script`, `style`, `noscript`, `aria-hidden`, `hidden`, `display:none` y `type=hidden`. `modality` es `unknown`, la URL es la canónica `https://www.linkedin.com/jobs/view/<id>`, `company` es `""` si no hay línea y `location` es `None` si no hay; nada se inventa. Sin id no hay tarjeta. Los resultados salen en orden del documento y deduplicados con `deduplicate_offers`; una página sin resultados es una tupla vacía, no un error.

`extract_offer_detail`, en `job_helper.domain.offer_detail`, extrae del HTML de detalle el texto visible de dos secciones, reconocidas por el texto de sus encabezados y no por clases CSS de LinkedIn: la descripción va del encabezado «Descripción» al siguiente encabezado de sección; el contacto de contratación, del encabezado «Conoce al equipo de contratación» al siguiente. `OfferDetail` trae `description` y `hiring_contact`, ambos `str | None`, y además `company_trust_signals` y `company_size`. Esos dos salen del texto visible fuera de las dos secciones: una señal se detecta por su texto como palabra completa, sin distinguir mayúsculas («verificada» o «verified», número seguido de «empleados», «Fundada en» seguido de un año, «agencia de selección» o «consultora», «republicada» o «reposted»), y un rango «A–B empleados» da el tamaño (A, B), un número N da (N, N). Solo se conservan esos campos derivados; el resto del texto de la página no se devuelve. Sin encabezado o sin texto visible, el campo sale `None`. Los criterios de visibilidad son los de la tarjeta: se ignoran `script`, `style`, `noscript`, `aria-hidden`, `hidden`, `display:none` y `type=hidden`; espacios colapsados y orden del DOM. El contacto trae nombres y cargos de reclutadores: son datos personales de terceros que viven solo en memoria durante la ejecución y no se persisten. El aviso a esas personas está en «Aviso a equipos de contratación».

`LinkedInJobSearch`, en `job_helper.infrastructure.browser.linkedin_jobs`, recolecta de solo lectura sobre una página de Playwright y satisface de forma estructural el puerto `OfferSource` (`job_helper.application.offer_source`). `collect_cards(url, brake=...)` abre la URL con `goto` (`wait_until="load"` por defecto), comprueba el freno con la URL y el título reales de la página antes de desplazar, duerme `startup_delay`, hace scroll en pasos (3 de 800 píxeles por defecto, inyectables) con pausas `between_steps_delay`, espera la carga de nuevo y extrae las tarjetas del HTML tras una pausa `reading_delay`. `open_offer(card, brake=...)` abre el detalle de la tarjeta: `goto` a su URL, espera la carga, `brake.observe` con la URL y el título reales, un único `content()`, pausa `reading_delay` y `extract_offer_detail`; devuelve la tarjeta con `description`, `hiring_contact`, `company_trust_signals` y `company_size` actualizados y no toca el presupuesto. `collect_offers(urls, criteria=..., seen_ids=..., brake=..., budget=...)` recorta el presupuesto a los límites duros (`HARD_MAX_SEARCHES` 3, `HARD_MAX_OFFERS_OPENED` 30, `HARD_MAX_PROFILES_VISITED` 3; negativos a 0; `volume_budget()` ya recorta los máximos de `Limits` igual y no copia `fit_threshold`), no abre una página de búsqueda si `search_limit_reached()` y cuenta `record_search` por página, deduplica las tarjetas contra el conjunto `seen_ids` recibido por parámetro sin mutarlo —un ID visto no se abre—, aplica `exclude_offer` antes de abrir —la tarjeta excluida no se abre ni cuenta—, cuenta `record_offer_opened` solo por apertura real del detalle, aplica `exclude_offer` de nuevo sobre la oferta enriquecida y descarta la incumplida conservando consumida su apertura; para al llegar a `offer_limit_reached()`. No visita perfiles, no escribe en la página, no hace clic y no inicia sesión. `RiskDetectedError`, `RunBlockedError` y los fallos de navegación se propagan sin silenciarse. Devuelve las ofertas enriquecidas que superan el filtro y el presupuesto actualizado; no persiste nada ni crea `seen.json`. Los tests usan HTML guardado en `tests/fixtures/` y dobles de página, sin red ni LinkedIn real; los fixtures de detalle son ficticios; `HumanPacer` se fija con semilla y el `sleep` se dobla.

Playwright solo se importa en `job_helper.infrastructure.browser`; el dominio (`search_url`, `job_card`, `offer_detail`, `volume_budget`) no hace E/S. `OfferSource` existe como puerto de la aplicación y `LinkedInJobSearch` lo satisface; el caso de uso diario, `build_daily_shortlist`, lo usa.

## Shortlist diaria

`build_daily_shortlist`, en `job_helper.application.build_daily_shortlist`, lee el perfil y los criterios, recolecta ofertas, puntúa cada una con `score_offer` y devuelve como máximo cinco ofertas. Solo entran las que tienen un total igual o superior a `limits.fit_threshold`, ordenadas de mayor a menor total. Cada oferta de la lista muestra sus seis subpuntuaciones, su total y sus señales de confianza. `select_shortlist`, en `job_helper.domain.shortlist`, hace la selección y el orden.

La puntuación es determinista: no usa modelos ni azar. Seis subpuntuaciones de 0 a 100, con los pesos de `rubric` de `criteria.yaml`, forman el total:

- `stack_fit`: palabras completas del título y la descripción frente a los términos de «Dominado» (peso 1) y «En aprendizaje» (peso 0,7) del perfil.
- `seniority`: `preferences.desired_seniority` frente al nivel de la oferta. Coincidencia da 100; la oferta no dice nivel, 50; nivel distinto, 0.
- `modality_and_location`: mitad modalidad (remoto 100, híbrido 50, presencial 0, desconocida 50) y mitad ubicación, que vale 100 si contiene alguna de `preferences.locations`.
- `salary`: sin salario publicado, 100 o 0 según `rules.missing_salary_does_not_penalize`; con salario, da 0 por debajo de `preferences.salary.minimum`, 100 desde `desired` e interpolación lineal entre ambos.
- `company_trust`: señales de `preferences.company_trust_signals` presentes en la oferta, en proporción.
- `company_size`: 100 si el tamaño cae dentro de un rango de `preferences.company_size`; 0 si no.

`company_trust` y `company_size` pesan en el total, pero no excluyen una oferta. Las exclusiones de `exclude_offer` siguen siendo el único filtro duro. Las señales y el tamaño se extraen del detalle de la oferta y puntúan dentro de los 100 puntos de la rúbrica. El ajuste `rules.company_trust_signals` de `criteria.example.yaml` no interviene hoy en la puntuación; la lista que cuenta es `preferences.company_trust_signals`.

Cada ejecución marca como `visto` cada oferta que devuelve la recolección, pase o no el umbral. Las ofertas con cualquiera de los tres estados (`visto`, `rechazado` o `aplicado`) no se vuelven a abrir ni entran en el resumen diario. El puerto `OfferStateStore` tiene los atajos `mark_rejected` y `mark_applied`, pero hoy no hay CLI ni notebook que los llame. Cada escritura guarda el estado y la fecha de marcado en UTC (`AAAA-MM-DDTHH:MM:SSZ`); escribir sobre una oferta ya marcada cambia el estado y la fecha. El estado vive en `data/offer-state.sqlite`.

La raíz de composición es el paquete `job_helper.bootstrap`. `build_daily_shortlist_service` recibe la página de Chrome ya abierta, las rutas y los ajustes de la API; no lee `.env` ni el entorno. Quien llama abre y cierra la sesión de Chrome:

```python
from pathlib import Path

from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.bootstrap import build_daily_shortlist_service
from job_helper.infrastructure.ai.semantic_memory import AiSettings
from job_helper.infrastructure.browser.chrome_session import ChromeSession

session = ChromeSession()
session.start()
try:
    session.connect()
    daily = build_daily_shortlist_service(
        page=session.new_page(),
        profile_path=Path("profile.md"),
        criteria_path=Path("criteria.yaml"),
        data_dir=Path("data"),
        ai=AiSettings.from_env(),
    )
    shortlist = daily(BuildDailyShortlistCommand())
finally:
    session.close()
```

`AiSettings.from_env()` lee `OPENCODE_BASE_URL`, `OPENCODE_API_KEY` y `OPENCODE_CHAT_MODEL` del entorno. Exporta antes las variables de tu `.env` local, por ejemplo con `set -a; source .env; set +a`. Si `OPENCODE_CHAT_MODEL` no se define, vale `opencode-go/hy4-flash`.

## Datos de las ofertas y borrado manual

La shortlist guarda estos datos en `data/`, que git ignora:

- `data/offer-state.sqlite`: el ID de LinkedIn, el estado de cada oferta (visto, rechazado o aplicado) y la fecha de marcado en UTC. No guarda descripciones.
- `data/mem0-qdrant/`: los vectores de la memoria semántica, con el texto original del perfil y de cada oferta evaluada, y sus metadatos locales (ID de LinkedIn, empresa, URL y total de encaje de cada oferta). Lo guarda el Qdrant de `.mem0/`, que escucha solo en `127.0.0.1:6334`. Mem0 no extrae hechos de esos textos.
- `data/mem0_history.db`: el historial de Mem0, con las mismas operaciones y los mismos textos y metadatos.
- `data/mem0/`: la configuración de Mem0 (`config.json`). `MEM0_DIR` la fija a esta carpeta, y no a `~/.mem0/`.
- `data/runs.jsonl` y `data/run-block`: el log de ejecuciones y el fichero de bloqueo, como antes. Cada ejecución de la shortlist deja su registro en el log.

A la API de OpenCode van el texto del perfil, el título y la descripción de cada oferta evaluada, para los embeddings. El chat no recibe ese texto al guardar, porque Mem0 se llama sin inferencia. El ID de LinkedIn, la empresa, la URL y el total de encaje no se envían a la API: se guardan como metadatos locales en Mem0. Qdrant y el historial local (`data/mem0_history.db`) conservan el texto original de cada oferta evaluada y sus metadatos, durante 30 días. El perfil se guarda en la memoria, y cada ejecución reemplaza la copia anterior. El contacto de contratación (`hiring_contact`) no sale de la máquina: no entra en ningún texto enviado, en la memoria, en el estado, en los errores ni en los logs. La telemetría de Mem0 está desactivada en el código.

No hay borrado automático. La persona borra los datos a mano cuando pasan 30 días desde la evaluación de una oferta. Esta versión solo permite borrar la memoria entera, no oferta a oferta. Para borrarla:

```bash
docker compose -f .mem0/docker-compose.yml down
rm -rf data/mem0-qdrant data/mem0_history.db data/mem0
```

`down` para Qdrant y no borra nada: los datos quedan en `data/mem0-qdrant` hasta que los borras con `rm`. La memoria escribe solo en `data/`; no hay copias fuera de esa carpeta. Para que la shortlist vuelva a puntuar las ofertas ya vistas, borra también `data/offer-state.sqlite`.

## Aviso a equipos de contratación

El detalle de una oferta de LinkedIn puede nombrar a las personas de su equipo de contratación. job-helper lee esos nombres y cargos al extraer el detalle de la oferta. Aviso conforme al artículo 14 del RGPD, publicado aquí por ser la información individual desproporcionada (art. 14.5.b RGPD):

- **Responsable:** la persona que configura y ejecuta job-helper en su propio Mac. No hay organización detrás. El texto del perfil, el título y la descripción de cada oferta se envían a la API de OpenCode, que los trata por cuenta de la persona como encargada del tratamiento; el contrato de encargo está pendiente de verificar (CL-02).
- **Finalidad:** saber quién contrata antes de decidir si la persona busca o contacta ese perfil, en su propia búsqueda de empleo.
- **Datos tratados:** nombre y cargo tal como aparecen en la sección pública «Conoce al equipo de contratación» de la oferta. La fuente es la oferta pública de LinkedIn; los datos no se obtienen del interesado.
- **Base jurídica:** interés legítimo de la persona usuaria (art. 6.1.f RGPD), con el test de tres partes documentado en `docs/dpia.md`.
- **Conservación:** el contacto de contratación solo vive en memoria durante la ejecución. No se escribe en disco, no sale de la máquina y no entra en la memoria semántica ni en el estado. El título y la descripción de la oferta, que pueden mencionar al equipo, sí se envían a la API de OpenCode; el ID, la empresa, la URL y el total se guardan como metadatos locales. Todo ello se guarda en Qdrant y en el historial local durante 30 días, con borrado manual (sección «Datos de las ofertas y borrado manual»).
- **Derechos:** acceso, rectificación, supresión, limitación, portabilidad y oposición. Se ejercen hablando directamente con la persona responsable del proyecto, que atiende la petición sin tratamiento adicional.
- **Más información:** `docs/dpia.md` y `docs/CONSTITUTION.md`, sección «Datos personales».

Si una versión futura persiste `hiring_contact`, esta exención decaerá y el aviso deberá reevaluarse antes de ese cambio.

## Freno de riesgo y log de ejecuciones

`detect_risk`, en `job_helper.domain.risk_signal`, clasifica una página por su URL y su título y devuelve la señal `CAPTCHA`, `UNUSUAL_ACTIVITY` o `SESSION_CLOSED`, o ninguna. Si la página encaja con varias señales, gana la primera en ese orden.

`RunBrake`, en `job_helper.application.run_brake` y creado por `build_run_brake` con el reloj inyectable, controla una ejecución: `start(limits=...)` la rechaza con `RunBlockedError` mientras exista el fichero de bloqueo; `observe(url=..., title=...)` registra la página —la URL guardada no lleva consulta ni fragmento— y, si hay señal, escribe el bloqueo, deja el log y para la ejecución con `RiskDetectedError`; `finish(result=...)` deja el log de la ejecución completada. Cada ejecución terminada deja exactamente un registro. `LinkedInJobSearch` recibe el freno por parámetro y llama `observe` en cada página que abre. El caso de uso diario crea un freno por ejecución con `build_run_brake` en `job_helper.bootstrap`, sobre `FileRunBlocker` y `JsonRunLog` de `data/`.

El fichero de bloqueo es `data/run-block`, que escribe `FileRunBlocker` (`job_helper.infrastructure.storage.run_block`) con la señal y la fecha en JSON. El bloqueo se decide por la existencia del fichero, sin interpretar su contenido, y no hay desbloqueo automático: ninguna ruta del código lo borra; solo el borrado manual reactiva las ejecuciones.

El log es `data/runs.jsonl`, que escribe `JsonRunLog` (`job_helper.infrastructure.storage.run_log`): una línea JSON por ejecución con `started_at`, `finished_at`, `pages` (cada una con `url` y `visited_at`), `max_searches`, `max_offers_opened`, `max_profiles_visited`, `signal` y `result`; fechas en ISO 8601 UTC y `result` `stopped_by_risk` en la ejecución frenada. El log no recibe cookies, valores del `.env`, datos del perfil de Chrome, datos reales de la búsqueda ni contenido de páginas. `data/` sigue ignorado por git; el log y el fichero de bloqueo se conservan hasta que la persona los borra a mano.

## Requisitos

- uv
- Python 3.13, fijado en `.python-version`. `uv sync` usa un Python 3.13 gestionado por uv.
- Docker, para el Qdrant de la memoria semántica (`.mem0/docker-compose.yml`)
- Una clave de la API de OpenCode en el `.env` local. `.env.example` trae solo los nombres de las variables
- Chrome, para la sesión controlada por CDP

## Comandos

Instalar las dependencias:

```bash
uv sync
```

Levantar el Qdrant de la memoria, en `127.0.0.1:6334`:

```bash
docker compose -f .mem0/docker-compose.yml up -d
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
