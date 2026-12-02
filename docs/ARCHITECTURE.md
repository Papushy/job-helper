# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. El mapa se adapta al árbol que ya hay; no reorganiza carpetas. Objetivo, alcance y principios del proyecto: [docs/CONSTITUTION.md](CONSTITUTION.md).

job-helper es un paquete Python (`src/job_helper/`) gestionado con uv. La interfaz prevista es un notebook de Jupyter. Las piezas marcadas como «prevista» llegan en issues posteriores; su ruta ya está fijada aquí.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/` | Prevista: `notebooks/daily.ipynb`. Llama a los casos de uso a través de `job_helper.composition`; no importa dominio ni infraestructura. |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos. `browser_session.py`: puerto `BrowserSession` y su error técnico `BrowserSessionError`. `run_blocker.py`: puerto `RunBlocker`. `run_log_writer.py`: `PageVisit`, `RunLogEntry` y puerto `RunLogWriter`. `run_brake.py`: el freno `RunBrake`, su fábrica `build_run_brake` y los errores `RunBlockedError` y `RiskDetectedError`. Puertos previstos: `OfferSource`, `OfferScorer` y `ProfileSummarizer`. |
| Dominio | `src/job_helper/domain/` | Conceptos y reglas: `JobOffer`, criterios, filtro de exclusión, deduplicación, `VolumeBudget` con límites duros, construcción de URLs de búsqueda (`search_url`), extracción de tarjetas mínimas de oferta (`job_card`), `human_pacer` (cálculo de pausas), `session_policy` (veredicto de la sesión de LinkedIn) y `risk_signal` (detección de señales de riesgo). |
| Infraestructura | `src/job_helper/infrastructure/` | `browser/`: `chrome_session.py` es el adaptador de Chrome del puerto `BrowserSession`, por CDP con Playwright; `linkedin_jobs.py` es el adaptador de solo lectura que recolecta tarjetas de oferta sobre una página de Playwright; `port_lease.py` arrienda el puerto local de depuración y su fichero en `data/`; `sleep.py` hace el `time.sleep` real. `ai/`: LangChain y LangGraph con Ollama. `storage/`: `criteria.py` lee el YAML de criterios y devuelve `Criteria`; `run_block.py` escribe y consulta el fichero de bloqueo de ejecuciones en `data/`; `run_log.py` añade una línea JSON por ejecución terminada al log de `data/`. |
| Shared | `src/job_helper/shared/` | Catálogo y fábrica en `errors.py`. No importa dominio, aplicación ni infraestructura. |
| Platform | Sin carpeta | Se crea `src/job_helper/platform/` si hace falta. |
| Raíz de composición | `src/job_helper/composition.py` | Único sitio donde se crean las dependencias concretas. |
| Pruebas | `tests/` | Suite actual: `tests/test_package.py`, `tests/test_local_templates.py`, `tests/test_dependencies.py`, `tests/test_import_linter.py`, `tests/domain/`, `tests/application/`, `tests/shared/` y `tests/infrastructure/`. Las pruebas del cargador, la sesión de Chrome (incluido `new_page`), el arrendamiento del puerto, el adaptador de recolección y los adaptadores de fichero del freno están en `tests/infrastructure/`; las de la política de sesión, la detección de riesgo, la construcción de URLs y la extracción de tarjetas, en `tests/domain/`; las del freno con *fakes* en memoria y reloj falso, en `tests/application/`. Los HTML de LinkedIn guardados como *fixtures* de la recolección están en `tests/fixtures/`; las pruebas no usan red ni LinkedIn real. |
| Plantillas locales | `profile.example.md`, `criteria.example.yaml` | Raíz del repositorio, fuera de las capas. Texto de ejemplo con datos ficticios. `criteria.example.yaml` trae `accepted_languages` en el primer nivel, `modality` en cada búsqueda (un texto en la primera, una lista en la segunda) y `exclusions.required_languages` vacío. `profile.md` y `criteria.yaml` no se versionan. |
| Herramientas locales | `.langfuse/`, `.docs-rag/`, `.opencode/`, `.agents/`, `apm_modules/`, `.env`, `.delivery-workflow.yml` | delivery-workflow 2.7.0, sus skills, el RAG local de documentación y el monitoreo local de Langfuse v4.90.0. Fuera de las capas; no son código del proyecto. Todo queda ignorado por git salvo `.delivery-workflow.yml`, versionada con `mode: simple`. |

## Módulos

- Cómo se reconoce un módulo: el proyecto tiene un solo módulo, `job_helper`.
- API pública: los tipos y funciones de cada archivo de `src/job_helper/domain/` y de `src/job_helper/shared/`. Cada nombre se importa desde su archivo.

Los modelos del dominio son modelos de pydantic: heredan `DomainModel` de `src/job_helper/domain/model.py`, con `frozen=True` y `extra="forbid"`. Se construyen con campos con nombre y rechazan un campo que no declaran. `Modality` es una enumeración. El dominio no hace entrada ni salida.

| Archivo | Qué hace |
| --- | --- |
| `src/job_helper/shared/errors.py` | Catálogo y fábrica. `Kind` es una enumeración (`VALIDATION`, `NOT_FOUND`, `CONFLICT`). `ReasonSpec` es un modelo de pydantic con `frozen=True` y `extra="forbid"`. `DomainError` es una excepción. `REASONS` tiene la razón `weights_sum`, de tipo `Kind.VALIDATION`, con el mensaje `Los pesos de la rúbrica no suman 100.` `domain_error` arma el código `etiqueta.razón`, parte la etiqueta por el primer punto en entidad y campo, y deja el campo vacío si no hay punto. Con causa, guarda `cause` y `__cause__`. `fail` lanza ese error. |
| `src/job_helper/domain/model.py` | `DomainModel`: `ConfigDict(frozen=True, extra="forbid")`. Los modelos del dominio heredan esta base. |
| `src/job_helper/domain/modality.py` | `Modality`: `remote`, `hybrid`, `onsite`, `unknown`. |
| `src/job_helper/domain/job_offer.py` | `JobOffer`: ID de LinkedIn, título, empresa, modalidad y URL. Ubicación, descripción, `AnnualSalary`, seniority, tipo de contrato y sector pueden faltar. En el salario, mínimo y máximo pueden faltar por separado. |
| `src/job_helper/domain/criteria.py` | `Search`, `Limits`, `SalaryPreference`, `CompanySize`, `Preferences`, `Exclusions`, `Rubric`, `Rules` y `Criteria`, con `accepted_languages`. `Search.modalities` es una tupla de `Modality`. `Rubric` llama a `fail("rubric", "weights_sum")` cuando los seis pesos no suman 100. |
| `src/job_helper/domain/text_match.py` | `normalize` aplica NFD, quita las marcas `Mn` y hace `casefold`. `contains_term` exige que el carácter anterior y el posterior falten o no sean letra ni número Unicode. Un término que queda vacío no coincide. |
| `src/job_helper/domain/languages.py` | `LANGUAGE_NAMES` y `mentions_unaccepted_language`. Un nombre del diccionario que coincide con un idioma aceptado marca ese idioma, y el resto de sus nombres quedan aceptados. |
| `src/job_helper/domain/exclusion.py` | `exclude_offer` devuelve `ExclusionDecision`. El orden es `title_words` (título), `description_words` (descripción), `technologies` (título y descripción), `seniority`, `companies`, `sectors`, `contract_types` (cada uno su campo), `language`, `modality` y `salary`. Gana la primera coincidencia. `language` mira `accepted_languages` en el título y, si hay texto, en la descripción. `modality` descarta `onsite` o `hybrid` cuando `contains_term` no encuentra ninguna ciudad de `preferences.locations` en la ubicación, vacía si falta. `salary` descarta cuando hay máximo y es menor que `preferences.salary.minimum`. Sin coincidencia, `discarded` es falso y `rule` queda vacío. El filtro no lee `exclusions.required_languages`. |
| `src/job_helper/domain/deduplication.py` | `deduplicate_offers` conserva la primera oferta de cada ID de LinkedIn que no esté en los IDs vistos. Mantiene el orden, devuelve una tupla y no modifica el conjunto recibido. |
| `src/job_helper/domain/search_url.py` | Construcción de URLs de búsqueda de LinkedIn como regla pura. `LINKEDIN_JOBS_SEARCH_URL` es `https://www.linkedin.com/jobs/search/`. `build_search_url(search)` produce una URL con los parámetros en orden fijo `keywords`, `location`, `f_TPR` y `f_WT`, codificados y sin los vacíos: `keywords` une `roles` con ` OR `, `location` une `locations` con ` OR `, `f_TPR` es `posted_within` sin el prefijo `F_TPR_PREFIX` (`f_TPR=`) y `f_WT` une con `,` los códigos de `F_WT_CODES` (`onsite` `1`, `remote` `2`, `hybrid` `3`) en ese orden, sin repetidos y sin `unknown`. La base pierde su consulta y su fragmento. `accepted_languages`, `preferences`, `exclusions`, `rubric`, `rules` y `limits` no entran en la URL. `build_search_urls(criteria)` devuelve una URL por `Search`, en orden y sin duplicados exactos; no usa `limits`. Solo importa la biblioteca estándar y `job_helper.domain`. |
| `src/job_helper/domain/job_card.py` | Extracción de tarjetas mínimas de oferta como regla pura. `linkedin_id_from_url` saca `<id>` de un enlace `/jobs/view/<id>` (los caracteres hasta `/`, `?`, `#` o espacio); acepta enlaces relativos y `http`/`https` con o sin `www`; `None`, vacío, `#` u otro esquema (`javascript:`, `mailto:`) devuelven `None`. `jobs_view_url` arma la URL canónica con `LINKEDIN_JOBS_VIEW_URL`. `extract_job_cards(html)` construye un árbol propio con `html.parser.HTMLParser` y devuelve las tarjetas en orden del documento, deduplicadas con `deduplicate_offers` y `seen_ids` vacío. Una tarjeta es un `li`, `article`, `div` o `section` que contiene un enlace `/jobs/view/<id>`, el más interno; no se exige ninguna clase CSS de LinkedIn. Del texto visible en orden del DOM, con espacios colapsados, se ignoran `script`, `style`, `noscript`, `aria-hidden`, `hidden`, `display:none` y `type=hidden`: `title` es la primera línea dentro del enlace `/jobs/view/<id>` (si no hay, la primera de la tarjeta), `company` la primera fuera de enlace distinta del título (`""` si no hay) y `location` la siguiente distinta de ambas (`None` si no hay). `modality` es `unknown`. Sin id se descarta la tarjeta; HTML sin tarjetas devuelve una tupla vacía. Solo importa la biblioteca estándar y `job_helper.domain`. |
| `src/job_helper/domain/volume_budget.py` | `volume_budget` parte de cero y copia `max_searches`, `max_offers_opened` y `max_profiles_visited` de `Limits`, cada uno recortado entre 0 y su límite duro: `HARD_MAX_SEARCHES` 3, `HARD_MAX_OFFERS_OPENED` 30 y `HARD_MAX_PROFILES_VISITED` 3. No copia `fit_threshold`. Cada `record_search`, `record_offer_opened` y `record_profile_visited` devuelve otro presupuesto. La señal pasa a verdadero cuando la cuenta es mayor o igual que su máximo; pasada esa cuenta, la cuenta sigue subiendo y la señal sigue en verdadero. |
| `src/job_helper/domain/human_pacer.py` | `startup_delay`, `between_steps_delay` y `reading_delay` calculan segundos. No duermen. Usan el `random` global del módulo (excepción a inyectar el azar por parámetro; los tests fijan la semilla). `startup_delay` es uniforme en `[3.0, 12.0]`. `between_steps_delay` con probabilidad `0.12` es uniforme en `[8.0, 25.0]` y, si no, en `[0.8, 3.0]`. `reading_delay` usa `1.0 + 0.04 * len(text) + U` con `U` en `[-0.3, 0.8]` y no baja de `0.5`. |
| `src/job_helper/domain/session_policy.py` | Política de sesión de LinkedIn como regla pura. `LINKEDIN_SESSION_COOKIE` es `li_at` y `LOCAL_BIND_HOST` es `127.0.0.1`. `SessionVerdict` es una enumeración: `ACCEPTED`, `AUTOMATION_DETECTED` y `FIRST_LOGIN_REQUIRED`. `decide_session` recibe el indicador de automatización y los nombres de las cookies: con `webdriver` verdadero devuelve `AUTOMATION_DETECTED` aunque exista `li_at`; si no, devuelve `ACCEPTED` cuando `li_at` está entre los nombres y `FIRST_LOGIN_REQUIRED` cuando falta. Mira solo el nombre de la cookie, no su caducidad. Solo importa la biblioteca estándar. |
| `src/job_helper/domain/risk_signal.py` | Detección de señales de riesgo como regla pura. `RiskSignal` es una enumeración: `CAPTCHA`, `UNUSUAL_ACTIVITY` y `SESSION_CLOSED`. `detect_risk` recibe URL y título, los compara en minúsculas (`casefold`) con los marcadores de módulo y devuelve la primera señal que coincide en el orden CAPTCHA, actividad inusual, sesión cerrada; sin coincidencia devuelve `None`. CAPTCHA: URL con `/checkpoint` o título con `captcha` o `checkpoint`. Actividad inusual: título con `unusual activity`, `restricted` o `suspicious activity`. Sesión cerrada: URL con `/login` o `/authwall`, o título con `sign in` o `inicia sesión`. Solo importa la biblioteca estándar. |
| `src/job_helper/application/browser_session.py` | Puerto de sesión de navegador y su error técnico. `BrowserSession` es un `Protocol` comprobable en tiempo de ejecución con `start()`, `connect()`, `first_login()` y `close()`; los nombres no mencionan navegador ni tecnología de conexión y cualquier adaptador lo satisface de forma estructural. `BrowserSessionError` guarda `message`, el `hint` opcional y la causa en `__cause__`. Solo importa la biblioteca estándar. |
| `src/job_helper/application/run_blocker.py` | Puerto del bloqueo persistente. `RunBlocker` es un `Protocol` comprobable en tiempo de ejecución con `blocked()` y `block(signal, when)`. No tiene método de desbloqueo: el levantamiento es manual. Solo importa la biblioteca estándar. |
| `src/job_helper/application/run_log_writer.py` | Contrato del registro de ejecuciones. `PageVisit` (URL y fecha) y `RunLogEntry` (fechas de inicio y fin, páginas visitadas, los tres máximos de volumen, señal y resultado) son dataclasses congeladas con `slots`. `RunLogWriter` es un `Protocol` con `write(entry)`. Importa `RiskSignal` del dominio. |
| `src/job_helper/application/run_brake.py` | El freno de ejecuciones; uno por ejecución. `build_run_brake` recibe los puertos `RunBlocker` y `RunLogWriter` y el reloj por parámetro (por defecto `utc_now`) y devuelve un `RunBrake`. `start(limits=...)` lanza `RunBlockedError` si `blocker.blocked()` y, si no, guarda la fecha de inicio y los tres máximos de volumen de `Limits`; `fit_threshold` no llega al log. `observe(url=..., title=...)` sanea la URL con `urlsplit`/`urlunsplit` (tira consulta y fragmento), registra la `PageVisit` y llama a `detect_risk`; con señal, bloquea con la señal y la fecha, escribe el log con `result` `stopped_by_risk` (valor de contrato) y lanza `RiskDetectedError`, que guarda `.signal`. `finish(result=...)` escribe el log con señal nula. `observe` o `finish` sin ejecución activa fallan con `RuntimeError` y no escriben ficheros. |
| `src/job_helper/infrastructure/browser/chrome_session.py` | `ChromeSession`, adaptador de Chrome que satisface el puerto `BrowserSession` de forma estructural. Conserva lo específico de Chrome: el ejecutable por plataforma, las banderas `--remote-debugging-port` y `--user-data-dir` con el perfil dedicado `.job-helper/chrome-profile`, el lanzamiento con `subprocess` y la conexión `connect_over_cdp` con Playwright. `start()` delega el puerto en `LocalPortLease`, lanza Chrome como proceso normal, comprueba que sigue vivo y convierte el `OSError` del lanzamiento y el `PortLeaseError` en `BrowserSessionError`, sin dejar fichero de puerto. `connect()` evalúa `navigator.webdriver`, recoge los nombres de las cookies del contexto y llama a `decide_session`: el modo automatización se rechaza sin aviso y la falta de `li_at` pide usar el modo «primer login». `first_login()` abre Chrome visible con el mismo perfil, sin Playwright ni fichero de puerto, y termina cuando la persona cierra Chrome; no automatiza ningún paso del login. `close()` cierra la conexión CDP, detiene Playwright, termina Chrome y libera el arrendamiento; es idempotente y sirve en la ruta de error. `new_page()` devuelve una `Page` nueva de Playwright del contexto conectado; sin sesión conectada lanza `BrowserSessionError`; no cambia el puerto `BrowserSession` ni el arrendamiento. Recibe el lanzador del proceso, el selector de puerto, la fábrica de Playwright y la espera por parámetro; los tests los doblan. Playwright solo se importa aquí. |
| `src/job_helper/infrastructure/browser/linkedin_jobs.py` | `LinkedInJobSearch`, adaptador de solo lectura que recolecta tarjetas de oferta sobre una página de Playwright, tipada `Any`: el módulo no importa Playwright. Recibe la página, el `sleeper` (`sleep` del paquete por defecto), `scroll_steps` (3), `scroll_pixels` (800), `wait_until` (`load`) y el script de scroll (`window.scrollBy`) por parámetro; los tests los doblan. `collect_cards(url, brake=...)` hace `goto`, espera la carga, llama a `brake.observe` con la URL y el título reales de la página antes de desplazar, duerme `startup_delay`, hace scroll en pasos con `page.evaluate` y pausas `between_steps_delay`, espera la carga de nuevo y extrae con `extract_job_cards(page.content())` tras una pausa `reading_delay`. No escribe en la página, no hace clic, no inicia sesión ni actúa en LinkedIn. `collect_offers(urls, brake=..., budget=...)` recorta el presupuesto recibido a los límites duros 3/30/3 (negativos a 0), no abre una página si `search_limit_reached()`, cuenta `record_search` por página, deduplica con `deduplicate_offers` y cuenta `record_offer_opened` por oferta emitida hasta `offer_limit_reached()`; no llama a `record_profile_visited`. `RiskDetectedError` y `RunBlockedError` se propagan sin silenciarse. Devuelve las ofertas emitidas y el presupuesto actualizado; no persiste las ofertas. |
| `src/job_helper/infrastructure/browser/port_lease.py` | `LocalPortLease` arrienda el puerto local de depuración. `reserve(launch)` elige por intento un puerto libre en el host (`127.0.0.1` por defecto), llama a `launch(port)` y reintenta con otro puerto si el arranque falla con `EADDRINUSE`; escribe el fichero del puerto solo tras el arranque confirmado y sobrescribe uno obsoleto. Cualquier otro fallo propaga tras borrar el fichero: no queda fichero que anuncie una sesión viva. Agotados los intentos (5 por defecto), libera y lanza `PortLeaseError` con la última causa. `release()` borra el fichero y olvida el puerto; es idempotente. Recibe el selector de puerto por parámetro; los tests lo doblan. No importa Playwright ni `storage/`. |
| `src/job_helper/infrastructure/browser/sleep.py` | `sleep(seconds)` llama a `time.sleep`. No calcula duraciones. |
| `src/job_helper/infrastructure/storage/criteria.py` | `load_criteria` lee el YAML de criterios y devuelve `Criteria`. La ruta por defecto es `criteria.yaml`. En cada búsqueda, `modality` (un texto o una lista) pasa a `modalities`. |
| `src/job_helper/infrastructure/storage/run_block.py` | `FileRunBlocker`, adaptador que satisface el puerto `RunBlocker` de forma estructural. Ruta por defecto `data/run-block`. `blocked()` decide por la existencia del fichero (`os.path.lexists`), sin interpretar su contenido. `block(signal, when)` crea la carpeta padre y escribe `{"signal": ..., "blocked_at": <ISO 8601 UTC>}` con `os.open`, modo `0o600` y `O_NOFOLLOW`. Ningún método borra el fichero; el `OSError` de la escritura se propaga. No importa PyYAML, `browser/` ni `ai/`. |
| `src/job_helper/infrastructure/storage/run_log.py` | `JsonRunLog`, adaptador que satisface el puerto `RunLogWriter` de forma estructural. Ruta por defecto `data/runs.jsonl`. `write(entry)` crea la carpeta padre y añade una línea JSON con las claves del contrato en orden fijo: `started_at`, `finished_at`, `pages` (cada una `url` y `visited_at`), `max_searches`, `max_offers_opened`, `max_profiles_visited`, `signal` (valor de la enumeración o `null`) y `result`; fechas en ISO 8601 UTC. Abre el fichero con `O_APPEND`, modo `0o600` y `O_NOFOLLOW`. No importa PyYAML, `browser/` ni `ai/`. |

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Celdas delgadas: validan la entrada, invocan un caso de uso y muestran el resultado. |
| `src/job_helper/infrastructure/ai/` | Infraestructura | LangChain y LangGraph solo se importan aquí. |
| `src/job_helper/infrastructure/browser/` | Infraestructura | Playwright solo se importa aquí. |
| `src/job_helper/infrastructure/storage/` | Infraestructura | PyYAML solo se importa aquí. |

## Intensidad y organización

- Intensidad:
  - `job_helper`: completa. El dominio tiene filtro de exclusión, deduplicación, presupuesto de volumen con límites duros, construcción de URLs de búsqueda, extracción de tarjetas de oferta, cálculo de pausas humanas, política de sesión y detección de señales de riesgo. En `src/job_helper/domain/`, además de la biblioteca estándar, solo se importa `job_helper.domain`, `job_helper.shared` y `pydantic`. `human_pacer` usa el `random` global (excepción documentada). En `src/job_helper/shared/`, además de la biblioteca estándar, se importa `pydantic`. `src/job_helper/domain/` declara la capa en su docstring.
- Organización: solo por capa, dentro de `src/job_helper/`.
- Nombres de archivo: `snake_case.py`, según PEP 8.
- Unidades por archivo: un caso de uso por archivo; los puertos de la aplicación, un archivo por puerto.

## Estilo de los casos de uso

Funciones fábrica, el mismo estilo en todos los módulos (R-PAR-08). Cada caso de uso es una función que recibe los puertos y devuelve la función que ejecuta el caso de uso con su comando.

```python
def build_daily_shortlist(offers: OfferSource, scorer: OfferScorer):
    def execute(command: BuildDailyShortlistCommand) -> Shortlist: ...

    return execute
```

## Vocabulario de operaciones

Verbos del negocio con los que se nombran casos de uso, métodos, rutas y clientes de API (R-EST-09, R-EST-10). Antes de nombrar una operación, busca aquí su término; si no está, añádelo.

- Verbo de lectura: `load` (la configuración local se carga, no se consulta).

| Módulo | Operación | Qué significa en el negocio | Caso de uso y ruta |
| --- | --- | --- | --- |
| `job_helper` | excluir (`exclude`) | Descartar una oferta que incumple los criterios locales | `exclude_offer`, `src/job_helper/domain/exclusion.py` |
| `job_helper` | deduplicar (`deduplicate`) | Conservar la primera oferta de cada ID de LinkedIn no visto | `deduplicate_offers`, `src/job_helper/domain/deduplication.py` |
| `job_helper` | presupuestar volumen (`volume budget`) | Contar búsquedas, ofertas abiertas y perfiles visitados hasta su límite; los máximos se recortan a los límites duros 3, 30 y 3 | `volume_budget`, `src/job_helper/domain/volume_budget.py` |
| `job_helper` | pausar (`pace`) | Calcular pausas de ritmo humano antes y entre pasos | `startup_delay`, `between_steps_delay`, `reading_delay`, `src/job_helper/domain/human_pacer.py` |
| `job_helper` | decidir sesión (`decide session`) | Veredicto de la sesión de LinkedIn: aceptada, automatización detectada o primer login | `decide_session`, `src/job_helper/domain/session_policy.py` |
| `job_helper` | cargar criterios (`load criteria`) | Leer el YAML local y devolver `Criteria` | `load_criteria`, `src/job_helper/infrastructure/storage/criteria.py` |
| `job_helper` | arrendar puerto (`lease port`) | Reservar el puerto local de depuración y su fichero, y liberarlos | `LocalPortLease.reserve`, `LocalPortLease.release`, `src/job_helper/infrastructure/browser/port_lease.py` |
| `job_helper` | sesión de navegador (`browser session`) | Arrancar, conectar, primer login manual y cerrar el navegador controlado | `BrowserSession.start`, `connect`, `first_login`, `close`, `src/job_helper/application/browser_session.py` |
| `job_helper` | detectar riesgo (`detect risk`) | Clasificar una página de LinkedIn como CAPTCHA, actividad inusual o sesión cerrada | `detect_risk`, `src/job_helper/domain/risk_signal.py` |
| `job_helper` | frenar ejecución (`brake run`) | Controlar una ejecución y pararla ante una señal de riesgo | `build_run_brake`, `RunBrake.start`, `observe`, `finish`, `src/job_helper/application/run_brake.py` |
| `job_helper` | bloquear ejecución (`block run`) | Activar y consultar el bloqueo persistente; su levantamiento es manual | `RunBlocker.blocked`, `RunBlocker.block`, `FileRunBlocker`, `src/job_helper/application/run_blocker.py`, `src/job_helper/infrastructure/storage/run_block.py` |
| `job_helper` | registrar ejecución (`log run`) | Dejar el registro único de una ejecución terminada con sus páginas, límites, señal y resultado | `RunLogWriter.write`, `JsonRunLog`, `src/job_helper/application/run_log_writer.py`, `src/job_helper/infrastructure/storage/run_log.py` |
| `job_helper` | construir URL de búsqueda (`build search url`) | Construir la URL de búsqueda de LinkedIn desde los criterios locales, sin teclear en la página | `build_search_url`, `build_search_urls`, `src/job_helper/domain/search_url.py` |
| `job_helper` | extraer tarjetas (`extract job cards`) | Sacar del HTML las tarjetas mínimas de oferta: id de LinkedIn, título, empresa y ubicación | `extract_job_cards`, `linkedin_id_from_url`, `src/job_helper/domain/job_card.py` |
| `job_helper` | recolectar ofertas (`collect offers`) | Abrir las páginas de búsqueda de solo lectura con freno y presupuesto de volumen y emitir las tarjetas deduplicadas | `LinkedInJobSearch.collect_cards`, `LinkedInJobSearch.collect_offers`, `src/job_helper/infrastructure/browser/linkedin_jobs.py` |
| `job_helper` | preseleccionar (`shortlist`) — prevista | Lista diaria de hasta cinco ofertas que mejor encajan con el perfil | `build_daily_shortlist`, caso de uso previsto en `src/job_helper/application/` |
| `job_helper` | puntuar (`score`) — prevista | Puntuación local del encaje de una oferta con el modelo de Ollama | puerto `OfferScorer` previsto en `src/job_helper/application/` |

## Errores de dominio

- Cómo se entregan (excepciones o valores de error): excepciones, la forma natural de Python.
- Dónde vive el catálogo: `src/job_helper/shared/errors.py`. `src/job_helper/domain/errors.py` deja de ser la ruta del catálogo. `REASONS` contiene `weights_sum`: `Kind.VALIDATION` y el mensaje `Los pesos de la rúbrica no suman 100.` El catálogo sigue teniendo solo `weights_sum`.
- Error técnico de la carga: `CriteriaLoadError`, en `src/job_helper/infrastructure/storage/criteria.py`, con ruta, campo y causa.
- Error técnico de la sesión de navegador: `BrowserSessionError`, en `src/job_helper/application/browser_session.py`, forma parte del contrato del puerto y lo lanza cualquier adaptador; conserva la causa en `__cause__` y su mensaje no incluye la cookie, el perfil ni detalles internos. El aviso de usar el modo «primer login» se reserva para la falta de `li_at`.
- Error técnico del arrendamiento del puerto: `PortLeaseError`, en `src/job_helper/infrastructure/browser/port_lease.py`, conserva la última causa; el adaptador lo convierte en `BrowserSessionError`.
- Errores de la aplicación del freno: `RunBlockedError` y `RiskDetectedError`, en `src/job_helper/application/run_brake.py`. Son excepciones de la aplicación y no entran en el catálogo de `shared/errors.py`. `RiskDetectedError` guarda la señal en `.signal`; el mensaje de `RunBlockedError` nombra el borrado manual, sin detalles internos ni secretos.
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio (protocolo, logs, trazabilidad): el notebook muestra el mensaje del error de dominio; un error técnico se muestra sin detalles internos ni secretos.

Una sola forma en todos los módulos (R-ERR-05). Si no hay nada decidido, la natural del lenguaje.

## Verificación de fronteras

- Herramienta: import-linter, dependencia de desarrollo, configurada en `[tool.importlinter]` de `pyproject.toml`.
- Comando: `uv run lint-imports`.
- Tabla: `root_package = "job_helper"` e `include_external_packages = true`. Sin `[tool.importlinter]` el comando termina con código 1 y escribe «Could not read any configuration».

`[[tool.importlinter.contracts]]` declara cinco contratos:

1. **Capas de job_helper** (`layers`). De más alta a más baja: `job_helper.infrastructure`, `job_helper.application`, `job_helper.domain`, `job_helper.shared`. `job_helper.shared` es la capa más baja. Una capa superior puede importar de una inferior. Una inferior no importa de una superior.
2. **Independencia de adaptadores de infraestructura** (`independence`). `job_helper.infrastructure.browser`, `job_helper.infrastructure.ai` y `job_helper.infrastructure.storage` no se importan entre sí.
3. **Sin LangChain ni LangGraph fuera de ai** (`forbidden`). `job_helper.domain`, `job_helper.application`, `job_helper.infrastructure.browser`, `job_helper.infrastructure.storage`, `job_helper.composition` y `job_helper.shared` no importan `langchain` ni `langgraph`.
4. **Sin Playwright fuera de browser** (`forbidden`). `job_helper.domain`, `job_helper.application`, `job_helper.infrastructure.ai`, `job_helper.infrastructure.storage`, `job_helper.composition` y `job_helper.shared` no importan `playwright`.
5. **Sin PyYAML fuera de storage** (`forbidden`). `job_helper.domain`, `job_helper.application`, `job_helper.infrastructure.browser`, `job_helper.infrastructure.ai`, `job_helper.composition` y `job_helper.shared` no importan `yaml`.

El notebook no es un paquete Python: import-linter no lo analiza y sus imports se revisan a mano con la checklist (R-AGT-06).

Linter y formateador: Ruff (`uv run ruff check` y `uv run ruff format --check`). `ruff format` recorre `*.py`, `*.pyi`, `*.ipynb` y `*.md` (respeta `.gitignore`) y formatea los bloques Python del Markdown, incluido el ejemplo de este fichero.

**R-EST-06 (DEF)** El proyecto DEBERÍA verificar en integración continua las reglas R-GEN-04, R-DOM-01, R-PRE-04, R-SHR-01 y R-EST-02 con una herramienta automática de análisis de dependencias del ecosistema del proyecto, configurada con contratos de capas y de importaciones prohibidas sobre las rutas del mapa.

## Excepciones y decisiones

Cualquier salto de un INV o desviación de un DEBERÍA se registra aquí.

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-11-30 | R-AGT-07 | LangChain y LangGraph solo se importan en `src/job_helper/infrastructure/ai/`. | El dominio y la aplicación no dependen del proveedor de IA; el contrato «Sin LangChain ni LangGraph fuera de ai» lo comprueba. |
| 2026-11-30 | R-EST-06 | Sin integración continua: las fronteras se comprueban en local con `uv run lint-imports`. | El proyecto no tiene CI. |
| 2026-12-01 | R-DOM-01 | El dominio importa pydantic para sus modelos, sin entrada ni salida y sin Playwright, LangChain, LangGraph ni Jupyter. | Pydantic es la biblioteca de modelos del proyecto y los modelos que ya existen viven en el dominio. |
| 2026-12-01 | R-SHR-02 | El catálogo, incluida la razón `weights_sum`, vive en shared, junto con la fábrica. Shared no importa otras capas. | El dominio importa el catálogo y la fábrica desde `job_helper.shared.errors`. |
