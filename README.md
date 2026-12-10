# job-helper

job-helper es una ayuda personal para la búsqueda de empleo. Recoge ofertas de LinkedIn desde un Chrome controlado por CDP, las puntúa de forma determinista contra el perfil de la persona y le deja cada día una shortlist de hasta cinco ofertas. Con un CV canónico en `cv.md` y Ollama chat configurado, un CLI aparte puede redactar borradores de CV adaptado y cartas para ofertas de esa shortlist; no envía candidaturas ni genera PDF. Puede guardar además una memoria semántica con Mem0, que es opcional y se activa con `OLLAMA_BASE_URL`: sus embeddings los calcula Ollama en local y Mem0 se llama sin inferencia, así que no extrae hechos. Sin variables de Telegram ni `OLLAMA_BASE_URL` remota, los datos de la shortlist no salen de la máquina. Con memoria o redacción asistida, los textos van a Ollama según la URL configurada. Con las dos variables de Telegram, al terminar bien la shortlist se envía por HTTPS un resumen de las ofertas a la API de Telegram; ver «Telegram (opcional)». La forma normal de listar las ofertas es el notebook `notebooks/daily_shortlist.ipynb`, de Jupyter. El paquete Python está en `src/job_helper/`, y las capas y sus fronteras están en `docs/ARCHITECTURE.md`.

## Inicio rápido

Los comandos son de PowerShell, en Windows, y se ejecutan desde la raíz del proyecto. En macOS y Linux son los mismos, salvo `cp` en lugar de `Copy-Item`.

1. Instala los requisitos:
   - uv.
   - Python 3.13, fijado en `.python-version`. `uv sync` usa un Python 3.13 gestionado por uv.
   - Google Chrome. En Windows, `open_chrome` lo busca en `C:\Program Files\Google\Chrome\Application` y en `C:\Program Files (x86)\Google\Chrome\Application`.
2. Instala las dependencias:

   ```powershell
   uv sync
   ```

3. Copia las plantillas con datos ficticios y rellénalas en local:

   ```powershell
   Copy-Item profile.example.md profile.md
   Copy-Item criteria.example.yaml criteria.yaml
   Copy-Item cv.example.md cv.md
   ```

4. Comprueba el proyecto con las cuatro verificaciones:

   ```powershell
   uv run pytest
   uv run ruff check
   uv run ruff format --check
   uv run lint-imports
   ```

5. Si quieres la memoria semántica, prepárala como se describe en «Memoria semántica (opcional)».
6. Arranca Jupyter. Sin `.env`:

   ```powershell
   uv run jupyter lab
   ```

   Con `.env`:

   ```powershell
   uv run --env-file .env jupyter lab
   ```

7. Abre `notebooks/daily_shortlist.ipynb` y ejecuta la celda del paso 1. La primera vez, ejecuta también la del paso 2, inicia sesión en LinkedIn a mano y cierra Chrome por completo. Este login va antes de `open_chrome`, porque los dos usan el mismo perfil de Chrome.
8. En otra terminal, abre Chrome y no cierres su ventana mientras usas el listado:

   ```powershell
   uv run python -m job_helper.infrastructure.browser.open_chrome
   ```

9. En el notebook, ejecuta las celdas de los pasos 3 y 4, como se describe en «Notebook de la shortlist diaria».

## Memoria semántica (opcional)

La memoria guarda en Qdrant, en local, el texto del perfil y de cada oferta evaluada, con embeddings que calcula Ollama en tu equipo. La puntuación y la lista no dependen de ella. La activa `OLLAMA_BASE_URL`:

- **Sin `OLLAMA_BASE_URL`** (ausente o en blanco): la ejecución diaria termina completa, devuelve la lista y marca las ofertas como `visto`. No necesita `.env`, Ollama, Docker ni Qdrant y no crea `data/mem0/`, `data/mem0_history.db` ni `data/mem0-qdrant/`.
- **Con `OLLAMA_BASE_URL`:** si no es una URL http o https válida, la ejecución para antes de conectar con Chrome y el mensaje nombra la variable. Las otras dos variables son opcionales: `OLLAMA_EMBEDDING_MODEL` (por defecto `nomic-embed-text`) y `OLLAMA_EMBEDDING_DIMS` (por defecto `768`, un entero positivo).
- **Ollama o Qdrant no responden:** la ejecución no se detiene. Devuelve la lista con un aviso de memoria no disponible y omite la memoria en esa ejecución.

Los embeddings no salen de la máquina mientras `OLLAMA_BASE_URL` apunte a tu equipo (por ejemplo, `http://127.0.0.1:11434`). No hay coste de API. La colección de Qdrant lleva en el nombre el modelo y las dimensiones: si los cambias, se crea una colección nueva y los vectores anteriores no se migran.

Para activarla:

1. Instala Docker y Ollama, y descarga el modelo de embeddings con `ollama pull nomic-embed-text`.
2. Crea el `.env` y rellena `OLLAMA_BASE_URL`, y si quieres `OLLAMA_EMBEDDING_MODEL` y `OLLAMA_EMBEDDING_DIMS`. `.env.example` trae solo los nombres de las variables.

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

   El comando conserva un `.env` que ya existe. En macOS y Linux es `cp -n .env.example .env`.

3. Levanta el Qdrant de la memoria, que escucha en `127.0.0.1:6334`:

   ```powershell
   docker compose -f .mem0/docker-compose.yml up -d
   ```

4. Arranca Jupyter con `uv run --env-file .env jupyter lab`.

## Telegram (opcional)

Tras una shortlist exitosa, job-helper puede enviar un mensaje al chat que configures en Telegram para avisarte y revisar las ofertas sin abrir el notebook. La puntuación y la lista en el notebook no dependen de ello. El autor original encuadra ese envío en el interés legítimo de la búsqueda de empleo (RGPD 6.1.f), como propone en `docs/dpia.md`; quien usa el fork debe revisar esa base jurídica. Las activan `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en el entorno (por ejemplo `.env` cargado al arrancar Jupyter):

- **Sin las dos variables** (ausentes o en blanco): la ejecución diaria se comporta como hasta ahora; no hay llamada a la API de Telegram.
- **Con las dos variables:** tras construir la shortlist, se envía un mensaje con cada oferta de la lista: título, empresa, modalidad, ubicación si existe, puntuación total de encaje y URL. Si ninguna oferta supera el umbral, el mensaje avisa brevemente de que hoy no hay shortlist.
- **Solo una variable definida:** la ejecución para antes de conectar con Chrome y el mensaje nombra la variable que falta (`TELEGRAM_BOT_TOKEN` o `TELEGRAM_CHAT_ID`).
- **La API no responde o devuelve error:** la función devuelve la shortlist igual; el fallo queda en el log sin token, sin chat id ni otros secretos.

El mensaje no incluye la descripción completa de la oferta ni el contacto de contratación (`hiring_contact`). No se guarda historial de mensajes en disco. La llamada usa HTTPS a `api.telegram.org`. Quien activa el bot evalúa a Telegram como destinatario del resumen; `docs/security.md` y `docs/dpia.md` describen el flujo.

Para activarlo, añade las dos variables a `.env` (`.env.example` trae los nombres) y arranca Jupyter con `uv run --env-file .env jupyter lab`, como en el paso 6 del inicio rápido.

## Perfil y criterios

Los ficheros reales `profile.md` y `criteria.yaml` no se suben: `.gitignore` los deja fuera. El repositorio solo guarda las plantillas `profile.example.md` y `criteria.example.yaml`.

`load_criteria`, en `job_helper.infrastructure.storage.criteria`, lee `criteria.yaml` y devuelve `Criteria`. La ruta por defecto es `criteria.yaml` en el directorio de trabajo. `preferences.desired_seniority` es obligatorio: `junior`, `mid` o `senior`. Un `criteria.yaml` sin ese campo no carga, y el error de `CriteriaLoadError` nombra el campo. `accepted_languages` es una clave de primer nivel. Quien ya tiene un `criteria.yaml` local añade `accepted_languages` y `preferences.desired_seniority` para que el cargador lo acepte.

`FileProfileSource`, en `job_helper.infrastructure.storage.profile`, lee `profile.md` en UTF-8. Un fichero ausente, ilegible o vacío lanza `ProfileLoadError`, con la ruta y la causa.

## Chrome y sesión de LinkedIn

Chrome lo abre a mano el script `open_chrome`, en `job_helper.infrastructure.browser.open_chrome`. Desde la raíz del proyecto, ejecuta `uv run python -m job_helper.infrastructure.browser.open_chrome`. Lanza Chrome con el perfil dedicado `.job-helper/chrome-profile`, `about:blank` y `--remote-debugging-port` en `127.0.0.1`, por defecto 9222; `--port N` elige otro puerto. Es la única bandera que añade: no lleva proxy, calentamiento ni banderas extra. Cuando el puerto responde como DevTools, escribe el número en `data/chrome-port`. Si Chrome no arranca o el puerto no responde, el script falla y no deja ese fichero. No termina Chrome: la ventana la cierra la persona.

`ChromeSession`, en `job_helper.infrastructure.browser.chrome_session`, no arranca Chrome. `connect()` lee el puerto de `data/chrome-port` (9222 si falta o no es válido) y conecta por CDP. No toca el perfil real de Chrome de la persona. El perfil y `data/` quedan fuera de git.

La sesión de LinkedIn se detecta por la cookie `li_at`. Si falta, el error pide usar el modo «primer login»: `first_login()` abre Chrome visible con el mismo perfil y termina cuando la persona lo cierra tras iniciar sesión a mano. La forma normal de hacerlo es la celda del paso 2 del notebook, que llama a `bootstrap.first_login()`. El código no teclea credenciales ni envía mensajes, solicitudes de conexión o candidaturas. Sí escribe en la caja de búsqueda y en la caja de ubicación del filtro, y pulsa los filtros.

Al terminar, `close()` corta la conexión CDP, suelta Playwright y borra `data/chrome-port`. No termina Chrome. El puerto de depuración escucha solo en `127.0.0.1` mientras Chrome esté abierto con el script.

## Recolección de ofertas

La recolección escribe en LinkedIn solo lo que la búsqueda necesita, y no construye URLs con `keywords` ni `geoId`. `build_search_steps`, en `job_helper.domain.search_url`, convierte cada `Search` de `Criteria` en un paso: la consulta, la ubicación y la fecha. Un `Search` da un paso y admite una sola ubicación; con varias, falla con `search.location.several_locations`. La consulta son los roles unidos con « OR » y, después, la modalidad escrita como texto («remote», «hybrid» u «on-site»). Una ubicación fuera del mapa falla con `search.location.unknown_location`.

`LinkedInJobSearch` abre la página base de búsqueda sin parámetros, escribe la consulta en la caja de búsqueda y pulsa Enter. Después elige la ubicación en el filtro: escribe su nombre en la caja del filtro y hace clic en la opción sugerida. El `geoId` de esa opción debe coincidir con el mapa local (Unión Europea, España, Polonia, Madrid y Madrid y alrededores); si no coincide, falla con `search.location.geo_mismatch`. La fecha se aplica por «Todos los filtros», el radio de la fecha y «Mostrar resultados»; el desplegable rápido de fecha no filtra y no se usa. Antes de contar tarjetas, espera a que desaparezca «Actualizando tu búsqueda…» y a que el contador de resultados sea estable.

`extract_job_cards`, en `job_helper.domain.job_card`, extrae del HTML el id de LinkedIn, el título, la empresa y la ubicación de cada oferta; no depende de las clases CSS de LinkedIn. Reconoce dos formas de tarjeta: el elemento con `componentkey="job-card-component-ref-<id>"`, con `<id>` numérico, aunque no tenga enlace, y el elemento que contiene un enlace `/jobs/view/<id>`. Un mismo id produce una sola oferta, con la URL canónica `/jobs/view/<id>`.

`extract_offer_detail`, en `job_helper.domain.offer_detail`, saca el texto visible de la descripción y de la sección «Conoce al equipo de contratación», y las señales de confianza y el tamaño de empresa. El resto del texto de la página no se devuelve.

`LinkedInJobSearch`, en `job_helper.infrastructure.browser.linkedin_jobs`, satisface el puerto `OfferSource`. `collect_offers` aplica los límites duros: 3 búsquedas, 30 ofertas abiertas y 3 perfiles visitados. Una oferta excluida no se abre, y una oferta ya vista no se vuelve a abrir. No visita perfiles, no escribe en otros campos que la caja de búsqueda y la caja de ubicación del filtro, no hace clic en resultados y no inicia sesión. Los clics se limitan a elegir la ubicación y la fecha en los filtros. `RiskDetectedError` y `RunBlockedError` se propagan sin silenciarse. La recolección no persiste nada.

## Notebook de la shortlist diaria

El notebook `notebooks/daily_shortlist.ipynb` es la forma normal de listar las cinco ofertas. Arranca Jupyter desde la raíz del proyecto, como en el paso 6 del inicio rápido:

```powershell
uv run jupyter lab
```

Con la memoria semántica, carga las variables con `uv run --env-file .env jupyter lab`.

Abre `notebooks/daily_shortlist.ipynb` y ejecuta las celdas en orden, de arriba abajo. El notebook está dividido en cuatro pasos:

1. **Preparar el entorno.** La celda comprueba que existen `profile.md` y `criteria.yaml` en la raíz; si falta alguno, lo nombra.
2. **Primer login de LinkedIn**, solo si no hay sesión guardada. La celda llama a `bootstrap.first_login()`, que abre Chrome con el perfil dedicado, imprime un aviso y no termina hasta que cierres el navegador. Busca la ventana —puede estar detrás de Jupyter o en otro espacio—, ve a `linkedin.com`, inicia sesión y cierra Chrome por completo. Esa celda solo deja la cookie de sesión en el perfil: no borra la shortlist ni escribe datos.
3. **Listar las ofertas.** Antes, abre Chrome con el script `open_chrome` (ver «Chrome y sesión de LinkedIn») y no lo cierres mientras usas el listado. La celda llama a `list_daily_shortlist`, de `job_helper.bootstrap`, que valida la configuración de la memoria si `OLLAMA_BASE_URL` está definida y la de Telegram si hay credenciales, se conecta al Chrome abierto en un hilo propio —Jupyter tiene un loop de asyncio donde la API síncrona de Playwright no arranca— y corta la conexión al terminar, también si falla. Si la shortlist termina bien, guarda la instantánea en `data/last-shortlist.json` (fecha UTC y hasta cinco ofertas con sus metadatos de puntuación) antes de notificar por Telegram, si aplica. Si Telegram está activo y la shortlist termina bien, envía el mensaje antes de devolver el resultado. La conexión no termina Chrome. Si LinkedIn pide verificación, detecta actividad inusual o cierra la sesión, Chrome queda abierto en la página de riesgo hasta que la persona lo cierra (ver «Freno de riesgo y log de ejecuciones»). Puede tardar varios minutos.
4. **Ver el resultado.** La celda muestra las ofertas con sus seis subpuntuaciones, su total y sus señales de confianza, o un mensaje si ninguna supera el umbral.

Los errores conocidos se muestran con su mensaje; los técnicos, con un texto genérico y sin trazas. La sección final «Solución de problemas» del notebook recoge la verificación de LinkedIn, la actividad inusual, la sesión cerrada, el campo obligatorio `preferences.desired_seniority` de `criteria.yaml`, los ficheros ausentes, el error técnico, `data/run-block` y los avisos de Qdrant y TensorFlow Lite.

El notebook se guarda sin salidas, para que los títulos, las empresas y las URLs de las ofertas no entren en git. Ruff lo revisa y lo formatea; import-linter no lo analiza.

La prueba de sesión cerrada puede dejar `data/run-block`. Mientras ese fichero exista, ninguna ejecución arranca. Para quitarlo, bórralo a mano, como se describe en «Freno de riesgo y log de ejecuciones».

## Shortlist diaria

`build_daily_shortlist`, en `job_helper.application.build_daily_shortlist`, lee el perfil y los criterios, recolecta ofertas, puntúa cada una y devuelve como máximo cinco. Solo entran las ofertas con total igual o superior a `limits.fit_threshold`, ordenadas de mayor a menor total. Cada oferta muestra sus seis subpuntuaciones, su total y sus señales de confianza.

La puntuación es determinista: no usa modelos ni azar. Seis subpuntuaciones de 0 a 100, con los pesos de `rubric` de `criteria.yaml`, forman el total: encaje del stack, nivel de seniority, modalidad y ubicación, salario, señales de confianza de la empresa y tamaño de empresa. Las exclusiones de `exclude_offer` son el único filtro duro; las señales y el tamaño pesan en el total, pero no excluyen una oferta.

Cada ejecución marca como `visto` cada oferta que devuelve la recolección, pase o no el umbral. Las ofertas `visto`, `rechazado` o `aplicado` no se vuelven a abrir ni entran en el resumen. `OfferStateStore` tiene los atajos `mark_rejected` y `mark_applied`; hoy no hay CLI ni celda del notebook que los llame.

Para scripts, el punto de entrada es `build_daily_shortlist_service`, en `job_helper.bootstrap`. Recibe la página de Chrome ya abierta, las rutas y, en `ai`, los ajustes de la API o `None` si la memoria está desactivada. No lee `.env` ni el entorno. Quien llama abre y cierra la sesión. El notebook no usa esta función: usa `list_daily_shortlist`, que abre y cierra Chrome por su cuenta y recibe el entorno por parámetro.

Ejemplo para scripts. Antes, abre Chrome con el script `open_chrome`, como se describe en «Chrome y sesión de LinkedIn»:

```python
from pathlib import Path

from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.bootstrap import build_daily_shortlist_service
from job_helper.infrastructure.ai.semantic_memory import MemorySettings
from job_helper.infrastructure.browser.chrome_session import ChromeSession

session = ChromeSession()
try:
    session.connect()
    daily = build_daily_shortlist_service(
        page=session.new_page(),
        profile_path=Path("profile.md"),
        criteria_path=Path("criteria.yaml"),
        data_dir=Path("data"),
        memory_settings=MemorySettings.optional_from_env(),
    )
    shortlist = daily(BuildDailyShortlistCommand())
finally:
    session.close()
```

`MemorySettings.optional_from_env()` devuelve `None` si `OLLAMA_BASE_URL` falta o está en blanco. Si está definida, lee también `OLLAMA_EMBEDDING_MODEL` (por defecto `nomic-embed-text`) y `OLLAMA_EMBEDDING_DIMS` (por defecto `768`), como `MemorySettings.from_env()`.

## Documentos de candidatura

El perfil en `profile.md` sirve para puntuar ofertas; el CV canónico en `cv.md` es aparte y alimenta la redacción asistida. La plantilla ficticia es `cv.example.md` (ignorada por git al copiarla a `cv.md`). Tras una shortlist exitosa, `list_daily_shortlist` deja `data/last-shortlist.json` con `generated_at` en UTC y hasta cinco entradas ordenadas (`linkedin_id`, título, empresa, URL y `fit_total`). La generación de candidatura usa esa instantánea; no sustituye al notebook ni corre sola.

El CLI es `python -m job_helper.bootstrap.generate_application_documents`. Exige `OLLAMA_BASE_URL` y `OLLAMA_CHAT_MODEL` en el entorno (ver `.env.example`; la memoria semántica de embeddings es independiente y opcional). Antes de abrir Chrome valida Ollama chat y muestra la instantánea guardada. Selecciona ofertas con `--offer` repetible o listas separadas por comas: posiciones `1`–`5` de la instantánea o el `linkedin_id` (si el ID es un solo dígito, usa `id:3` en lugar de `3` para no confundirlo con la posición). Por defecto lee `cv.md`, `data/`, `profile.md` y `criteria.yaml` en la raíz del proyecto; `--cv` y `--data-dir` cambian rutas. Si ya hay Markdown bajo `data/applications/<linkedin_id>/`, pide confirmación antes de sobrescribir; `--yes` la salta.

Abre la misma sesión CDP que la shortlist: en otra terminal, deja Chrome con `open_chrome` y no lo cierres. Por cada oferta vuelve a leer el detalle en LinkedIn con el freno de riesgo activo, envía a Ollama el CV canónico completo, la descripción actual del puesto y metadatos de la oferta (título, empresa, total de encaje), y escribe cinco ficheros Markdown en `data/applications/<linkedin_id>/`:

- `adapted-cv.es.md` y `adapted-cv.en.md`
- `cover-letter.es.md` y `cover-letter.en.md`
- `honesty-checklist.md` (puntos del puesto enlazados a secciones del CV canónico)

El contacto de contratación no entra en los prompts ni en los artefactos. Los textos son borradores para revisión humana; el código no envía candidaturas a LinkedIn ni genera PDF. Si alguna oferta falla, el resto puede seguir y el proceso termina con código distinto de cero. Los errores conocidos muestran mensaje seguro en stderr; ante riesgo detectado, Chrome puede quedar abierto como en la shortlist.

Ejemplo en PowerShell, con `.env` cargado:

```powershell
uv run --env-file .env python -m job_helper.bootstrap.generate_application_documents --offer 1 --offer 43210
```

## Freno de riesgo y log de ejecuciones

`detect_risk`, en `job_helper.domain.risk_signal`, clasifica una página por su URL, su título y los frames visibles, y devuelve `CAPTCHA`, `UNUSUAL_ACTIVITY`, `SESSION_CLOSED` o ninguna señal. No lee el contenido HTML. Cada señal lleva el marcador que coincidió y su origen, que es `url`, `título` o `iframe`. Los frames de telemetría conocidos (`li.protechts.net`, `cs.ns1p.net`, `merchantpool1.linkedin.com` y `www.google.com/recaptcha/enterprise/anchor`) se descartan antes de cualquier otra comprobación, así que no frenan aunque su URL lleve `uc=scraping`. Un iframe frena solo si es visible y su URL tiene `/checkpoint`, `captcha` o `uc=scraping`. Las URLs de los frames no se guardan en el registro, en los errores ni en los logs. La recolección observa cada página tras la carga y otra vez tras el desplazamiento o la lectura. `RunBrake`, en `job_helper.application.run_brake`, para la ejecución con `RiskDetectedError` ante una señal, escribe el bloqueo y deja el registro. Tras una `RiskDetectedError`, `list_daily_shortlist` deja Chrome abierto en la página de riesgo: `keep_open()` suelta Playwright, pero no borra el puerto ni termina el proceso. La verificación puede ser invisible y servirse en un iframe, así que se resuelve en esa ventana; después la persona cierra Chrome, borra `data/run-block` y vuelve a ejecutar la celda. Ante cualquier otro error, la conexión se corta con `close()` y Chrome sigue abierto hasta que la persona lo cierra.

El recolector desplaza la página con la rueda del ratón, no con JavaScript inyectado, y espera `domcontentloaded` con un plazo de 20 segundos. La pausa de lectura está acotada a 25 segundos aunque el HTML sea muy largo: un HTML completo de LinkedIn podía dejar la ejecución dormida durante horas.

El bloqueo es `data/run-block`, con la señal y la fecha en JSON. Mientras exista el fichero, ninguna ejecución arranca. No hay desbloqueo automático: solo el borrado manual lo quita.

El log es `data/runs.jsonl`: una línea JSON por ejecución con las fechas en UTC, las páginas visitadas con su URL saneada (sin consulta ni fragmento), los límites, la señal con su marcador y su origen (`signal_marker` y `signal_origin`), los avisos (`notices`) y el resultado. El único aviso es `zero_cards`: una búsqueda que no devuelve tarjetas lo añade cuando la página ya no muestra «Actualizando tu búsqueda…» y el contador es estable. La ejecución sigue con el resto de búsquedas. No recibe cookies, valores del `.env`, datos del perfil de Chrome ni contenido de páginas.

Protección de los dos ficheros al escribirlos:

- **macOS y Linux:** se abren con `O_NOFOLLOW` y modo `0600`.
- **Windows:** no se aplican `O_NOFOLLOW` ni el modo `0600`; el acceso depende de los permisos de la carpeta. Si la ruta de destino es un enlace simbólico, la escritura falla con `OSError` y el destino queda intacto. La comprobación y la apertura son dos pasos, no una operación atómica.

## Datos locales y borrado

`data/` está ignorado por git y contiene los datos locales de la shortlist y, si aplica, de candidatura y memoria.

- `data/last-shortlist.json`: la última instantánea de shortlist exitosa (fecha UTC y metadatos de hasta cinco ofertas). La sobreescribe cada listado que termina bien; la generación de candidatura la lee.
- `data/applications/<linkedin_id>/`: borradores Markdown de candidatura por oferta, solo si se ejecutó el CLI de generación; cinco ficheros por carpeta, como en «Documentos de candidatura».
- `data/offer-state.sqlite`: el ID de LinkedIn, el estado de cada oferta (visto, rechazado o aplicado) y la fecha de marcado en UTC. No guarda descripciones.
- `data/mem0-qdrant/`: los vectores de la memoria semántica, con el texto original del perfil y de cada oferta evaluada, y sus metadatos locales (ID de LinkedIn, empresa, URL y total de encaje). Qdrant escucha solo en `127.0.0.1:6334`. Mem0 no extrae hechos de esos textos. El almacenamiento de Qdrant lo fija `.mem0/docker-compose.yml` (`../data/mem0-qdrant`); solo la carpeta de Mem0 deriva de `data_dir`.
- `data/mem0_history.db`: el historial de Mem0, con los mismos textos y metadatos.
- `data/mem0/`: la configuración de Mem0. `MEM0_DIR` la fija a esta carpeta, y no a `~/.mem0/`.
- `data/runs.jsonl` y `data/run-block`: el log de ejecuciones y el fichero de bloqueo.

Con `OLLAMA_BASE_URL`, Ollama recibe el texto del perfil y el título y la descripción de cada oferta evaluada para calcular los embeddings cuando la memoria está activa. El CLI de generación de candidatura usa el mismo `OLLAMA_BASE_URL` y además `OLLAMA_CHAT_MODEL`: por oferta seleccionada envía el CV canónico completo, la descripción actualizada del puesto y metadatos de la oferta, y devuelve los borradores en Markdown. Si la URL apunta a tu equipo, ningún dato sale de la máquina; si apunta a otro host, ese host recibe los textos y su tratamiento es responsabilidad de quien lo configura. Sin `OLLAMA_BASE_URL` no se calculan embeddings ni se puede usar el chat de redacción. Mem0 se llama sin inferencia. El ID, la empresa, la URL y el total de encaje se guardan como metadatos locales. El contacto de contratación (`hiring_contact`) no sale de la máquina: no entra en ningún texto de la memoria, en los artefactos de candidatura, en el estado, en los errores ni en los logs. La telemetría de Mem0 está desactivada en el código.

Plazos de la memoria: cada oferta guardada lleva en sus metadatos locales `saved_at`, la fecha de guardado en UTC. El código aplica estos valores, que quien usa la herramienta tiene pendientes de decidir:

- **Bloqueo a los 30 días:** el texto original y los metadatos siguen en Qdrant y en el historial de Mem0, solo a efectos de conservación.
- **Supresión 5 años después del bloqueo:** el borrado manual suprime el vector y las filas del historial de la oferta.

El perfil en la memoria se reemplaza en cada ejecución. La instantánea de shortlist, los artefactos bajo `data/applications/`, el estado de las ofertas, el log y el fichero de bloqueo se conservan hasta que se borran a mano. No hay borrado automático de candidaturas ni de la instantánea.

El borrado de ofertas antiguas es una llamada que hace la persona; la shortlist no borra nada. Necesita la memoria configurada: `OLLAMA_BASE_URL` y Qdrant en marcha.

```python
from pathlib import Path

from job_helper.application.purge_old_offers import PurgeOldOffersCommand
from job_helper.bootstrap import build_purge_old_offers_service
from job_helper.infrastructure.ai.semantic_memory import MemorySettings

purge = build_purge_old_offers_service(
    data_dir=Path("data"),
    memory_settings=MemorySettings.from_env(),
)
result = purge(PurgeOldOffersCommand())
print(result.removed)
```

`removed` es el número de ofertas suprimidas. Las bloqueadas, las recientes, el perfil y las ofertas sin `saved_at` no cuentan ni se tocan. Las ofertas guardadas antes de esta versión no tienen `saved_at`, así que esta función no las suprime.

Para borrar la memoria entera a mano no hace falta Ollama. En PowerShell:

```powershell
docker compose -f .mem0/docker-compose.yml down
Remove-Item -Recurse -Force data/mem0-qdrant, data/mem0_history.db, data/mem0
```

En macOS y Linux, el segundo comando es `rm -rf data/mem0-qdrant data/mem0_history.db data/mem0`.

`down` detiene Qdrant y no borra datos: los datos quedan en `data/mem0-qdrant` hasta que borras la carpeta. Para que la shortlist vuelva a puntuar las ofertas ya vistas, borra también `data/offer-state.sqlite`.

Trazas de Langfuse: Langfuse es opcional y job-helper no lo necesita. Quien lo activa en su copia con `setup-langfuse` guarda trazas locales de los agentes, con 30 días de retención. El borrado inmediato es `setup-langfuse reset --drop-data`, y la skill pide confirmación antes de borrar.

## Aviso a equipos de contratación

El detalle de una oferta de LinkedIn puede nombrar a las personas de su equipo de contratación. job-helper lee esos nombres y cargos al extraer el detalle de la oferta. Aviso conforme al artículo 14 del RGPD, publicado aquí por ser la información individual desproporcionada (art. 14.5.b RGPD):

- **Responsable:** quien ejecuta job-helper en su equipo. No hay organización detrás.
- **Destinatarios:** sin Telegram ni memoria remota, el detalle no sale del equipo. Con memoria semántica, el título y la descripción de cada oferta evaluada, que pueden mencionar al equipo, los procesa Ollama en el equipo de quien ejecuta job-helper; no hay encargado del tratamiento por este concepto. Con las dos variables de Telegram, el resumen de la shortlist (título, empresa, modalidad, ubicación si existe, puntuación total y URL) llega a la API de Telegram; no va el contacto de contratación ni la descripción completa.
- **Finalidad:** saber quién contrata antes de decidir si la persona busca o contacta ese perfil, en su propia búsqueda de empleo.
- **Datos tratados:** nombre y cargo tal como aparecen en la sección pública «Conoce al equipo de contratación» de la oferta. La fuente es la oferta pública de LinkedIn; los datos no se obtienen del interesado.
- **Base jurídica:** interés legítimo (art. 6.1.f RGPD), con el test de tres partes de `docs/dpia.md`. El análisis es del autor original y quien usa este fork no lo ha revisado.
- **Conservación:** el contacto de contratación solo vive en memoria durante la ejecución. No se escribe en disco, no sale de la máquina y no entra en la memoria semántica, en los artefactos de candidatura ni en el estado.
  - **Sin memoria semántica ni artefactos de candidatura:** el título y la descripción de la oferta no se guardan en disco salvo la instantánea de shortlist (`data/last-shortlist.json`), que solo lleva metadatos de puntuación, no el texto del puesto.
  - **Con memoria semántica:** el título y la descripción se guardan en Qdrant y en el historial local de Mem0, con el ID, la empresa, la URL y el total como metadatos. El código bloquea la oferta a los 30 días y la suprime 5 años después con el borrado manual de «Datos locales y borrado»; son valores pendientes de decisión de quien usa la herramienta.
  - **Con generación de candidatura:** los cinco borradores Markdown por oferta quedan en `data/applications/<linkedin_id>/` hasta borrado manual. La descripción del refetch no se guarda como fichero aparte; solo circula hacia Ollama chat durante la generación.
- **Derechos:** acceso, rectificación, supresión, limitación, portabilidad y oposición. Se ejercen hablando directamente con quien ejecuta job-helper, que atiende la petición sin tratamiento adicional.
- **Más información:** `docs/dpia.md` y `docs/CONSTITUTION.md`, sección «Datos personales».

Si una versión futura persiste `hiring_contact`, esta exención decaerá y el aviso deberá reevaluarse antes de ese cambio.

## Documentación

| Documento | Para qué |
| --- | --- |
| [docs/CONSTITUTION.md](docs/CONSTITUTION.md) | Objetivo, alcance, principios y datos personales. |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Capas, módulos y fronteras. |
| [docs/security.md](docs/security.md) | Modelo de amenazas orientativo. |
| [docs/dpia.md](docs/dpia.md) | Evaluación de impacto (RGPD). |
| [docs/ai-act.md](docs/ai-act.md) | Clasificación orientativa del AI Act. |
| [docs/system-card.md](docs/system-card.md) | Ficha del sistema. |
| [AGENTS.md](AGENTS.md) | Cómo trabajan los agentes en este repo. |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) | Issues, ramas, commits y pull requests. |

## Mantenimiento, origen y licencia

Este fork lo mantiene `Papushy`. El proyecto original es de xFNighTMaRe y está en <https://github.com/venturars/job-helper>. Se distribuye bajo la licencia GPLv3 (ver `LICENSE`). Conserva [NOTICE](NOTICE) si reutilizas el código.
