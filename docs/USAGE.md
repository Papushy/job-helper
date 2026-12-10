# Uso

Cómo lanzar la shortlist, generar documentos de candidatura, qué deja cada ejecución en disco y qué hacer cuando algo falla. Arranque en el [README](../README.md); perfil, criterios y `.env` en [CONFIGURATION.md](CONFIGURATION.md); lista de comandos en [COMMANDS.md](COMMANDS.md).

## Memoria semántica (opcional)

La memoria guarda en Qdrant, en local, el texto del perfil y de cada oferta evaluada, con embeddings que calcula Ollama en tu equipo. La puntuación y la lista no dependen de ella. La activa `OLLAMA_BASE_URL` (ver [CONFIGURATION.md](CONFIGURATION.md#memoria-semántica)).

Para activarla:

1. Instala Docker y Ollama, y descarga el modelo de embeddings con `ollama pull nomic-embed-text`.
2. Crea `.env` desde `.env.example` y rellena `OLLAMA_BASE_URL`, y si quieres `OLLAMA_EMBEDDING_MODEL` y `OLLAMA_EMBEDDING_DIMS`.
3. Levanta Qdrant con `docker compose -f .mem0/docker-compose.yml up -d`.
4. Arranca Jupyter con `uv run --env-file .env jupyter lab`.

La colección de Qdrant lleva en el nombre el modelo y las dimensiones: si los cambias, se crea una colección nueva y los vectores anteriores no se migran.

## Telegram (opcional)

Tras una shortlist exitosa, job-helper puede enviar un mensaje al chat configurado. Requiere `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`. Sin las dos, no hay llamada a la API. Con las dos, el mensaje lista cada oferta de la shortlist (título, empresa, modalidad, ubicación si existe, puntuación total y URL). Si ninguna supera el umbral, avisa brevemente.

El autor original encuadra ese envío en interés legítimo (RGPD 6.1.f), como en `docs/dpia.md`; quien usa el fork debe revisar esa base jurídica. Detalle de amenazas en `docs/security.md`.

## Chrome y sesión de LinkedIn

Chrome lo abre `uv run python -m job_helper.infrastructure.browser.open_chrome`. Lanza Chrome con el perfil dedicado `.job-helper/chrome-profile`, `about:blank` y depuración remota en `127.0.0.1` (puerto por defecto 9222). Cuando el puerto responde, escribe el número en `data/chrome-port`.

`ChromeSession` no arranca Chrome: `connect()` lee el puerto y conecta por CDP. La sesión de LinkedIn se detecta por la cookie `li_at`. Si falta, el error pide el modo «primer login» (`bootstrap.first_login()` en la celda 2 del notebook).

Pon la interfaz de LinkedIn en **inglés**. El adaptador localiza la caja de búsqueda y lee etiquetas por texto en inglés.

> **Aviso.** Automatizar LinkedIn va contra sus condiciones de uso y puede acabar en restricciones de la cuenta. El proyecto lo hace a bajo volumen, con límites de `criteria.yaml` y sesión iniciada a mano; su uso es responsabilidad de quien lo ejecuta.

## Recolección de ofertas

La recolección no construye URLs con `keywords` ni `geoId` arbitrarios. `build_search_steps` convierte cada `Search` de `Criteria` en un paso. `LinkedInJobSearch` abre la búsqueda, escribe la consulta, elige ubicación en el filtro (validando `geoId` del mapa local) y aplica la fecha por «Todos los filtros».

Límites duros por ejecución (valores por defecto en `criteria.example.yaml`): 3 búsquedas, 30 ofertas abiertas y 3 perfiles visitados. Una oferta excluida no se abre; una ya vista no se reabre. `RiskDetectedError` y `RunBlockedError` se propagan sin silenciarse.

`extract_job_cards` y `extract_offer_detail` documentan qué campos se leen del HTML. La recolección no persiste ofertas por sí sola.

## Notebook de la shortlist diaria

`notebooks/daily_shortlist.ipynb` es la forma habitual de listar hasta cinco ofertas. Arranca Jupyter desde la raíz ([COMMANDS.md](COMMANDS.md#ejecutar)).

Celdas en orden:

1. **Preparar el entorno.** Comprueba `profile.md` y `criteria.yaml`.
2. **Primer login de LinkedIn**, solo si hace falta. `bootstrap.first_login()`; cierra Chrome tras iniciar sesión.
3. **Listar las ofertas.** Antes, deja Chrome abierto con `open_chrome`. Llama a `list_daily_shortlist`; guarda `data/last-shortlist.json` si termina bien; opcionalmente notifica por Telegram.
4. **Ver el resultado.** Muestra ofertas con subpuntuaciones, total y señales de confianza.

El notebook se versiona sin salidas. La sección «Solución de problemas» al final del notebook recoge verificación de LinkedIn, `data/run-block`, `preferences.desired_seniority`, avisos de Qdrant, etc.

## Shortlist diaria

`build_daily_shortlist` lee perfil y criterios, recolecta, puntúa de forma **determinista** (sin modelo de chat en la puntuación) y devuelve como máximo cinco ofertas con total ≥ `limits.fit_threshold`.

Seis subpuntuaciones (pesos en `rubric` de `criteria.yaml`) forman el total: stack, seniority, modalidad y ubicación, salario, señales de confianza y tamaño de empresa.

Cada ejecución marca como `visto` cada oferta que devuelve la recolección. Para scripts ver el ejemplo en el README histórico o `build_daily_shortlist_service` en `job_helper.bootstrap`.

## Documentos de candidatura

Tras una shortlist exitosa queda `data/last-shortlist.json`. El CLI `generate_application_documents` (ver [COMMANDS.md](COMMANDS.md#ejecutar)) exige `OLLAMA_BASE_URL` y `OLLAMA_CHAT_MODEL`, valida Ollama chat y refetch del detalle en LinkedIn con el freno de riesgo activo.

Por oferta escribe en `data/applications/<linkedin_id>/`:

- `adapted-cv.es.md` y `adapted-cv.en.md`
- `cover-letter.es.md` y `cover-letter.en.md`
- `honesty-checklist.md`

Son borradores; no envía candidaturas ni genera PDF. El contacto de contratación no entra en prompts ni artefactos.

## Freno de riesgo y log de ejecuciones

`detect_risk` clasifica `CAPTCHA`, `UNUSUAL_ACTIVITY`, `SESSION_CLOSED` u otras señales por URL, título e iframes visibles. Tras `RiskDetectedError`, puede quedar `data/run-block` y Chrome abierto en la página de riesgo.

Mientras exista `data/run-block`, ninguna ejecución arranca. Bórralo a mano tras revisar LinkedIn.

El log es `data/runs.jsonl`: una línea JSON por ejecución (páginas con URL saneada, límites, señal, resultado). No recibe cookies ni contenido del perfil.

`list_daily_shortlist` deja Chrome abierto ante riesgo; ante otros errores corta la conexión CDP sin terminar Chrome.

## Datos locales y borrado

`data/` está ignorado por git. Piezas principales:

| Ruta | Contenido |
| --- | --- |
| `data/last-shortlist.json` | Última shortlist exitosa. |
| `data/applications/<id>/` | Borradores de candidatura por oferta. |
| `data/offer-state.sqlite` | Estado visto / rechazado / aplicado. |
| `data/mem0-qdrant/`, `data/mem0_history.db`, `data/mem0/` | Memoria semántica (opcional). |
| `data/runs.jsonl`, `data/run-block` | Log y bloqueo por riesgo. |

Plazos de memoria (pendientes de decisión de quien usa la herramienta): bloqueo a 30 días y supresión manual a los 5 años tras el bloqueo, según el README de producto y `docs/CONSTITUTION.md`.

Borrado manual de memoria:

```powershell
docker compose -f .mem0/docker-compose.yml down
Remove-Item -Recurse -Force data/mem0-qdrant, data/mem0_history.db, data/mem0
```

En macOS/Linux: `rm -rf` en esas rutas. Para olvidar ofertas ya vistas, borra también `data/offer-state.sqlite`.

`purge_old_offers` en bootstrap suprime ofertas antiguas en memoria cuando está configurada; ver código y tests.

Langfuse opcional: `setup-langfuse reset --drop-data` borra trazas locales (30 días de retención si está activo).

## Aviso a equipos de contratación

El detalle de una oferta puede nombrar personas del equipo de contratación. Aviso conforme al artículo 14 del RGPD (art. 14.5.b cuando la información individual es desproporcionada):

- **Responsable:** quien ejecuta job-helper en su equipo.
- **Destinatarios:** sin Telegram ni memoria remota, el detalle no sale del equipo; con memoria, Ollama en local procesa título y descripción; con Telegram, solo el resumen de shortlist (sin contacto ni descripción completa).
- **Finalidad:** búsqueda de empleo personal.
- **Datos:** nombre y cargo de la sección pública «Conoce al equipo de contratación».
- **Base jurídica:** interés legítimo (art. 6.1.f RGPD); test en `docs/dpia.md` del autor original, sin revisión de este fork.
- **Conservación:** el contacto solo vive en memoria durante la ejecución; no entra en memoria semántica ni artefactos.
- **Derechos:** ante quien ejecuta la herramienta.
- **Más información:** `docs/dpia.md`, `docs/CONSTITUTION.md` (Datos personales).

## Errores

| Situación | Qué hacer |
| --- | --- |
| Faltan `profile.md` o `criteria.yaml` | Copia las plantillas (paso 4 del README). |
| `CriteriaLoadError` / campo obligatorio | Corrige `criteria.yaml`; revisa `desired_seniority` y `accepted_languages`. |
| `ProfileLoadError` | Rellena `profile.md` en UTF-8. |
| Ollama no responde (memoria o chat) | Levanta Ollama y los modelos configurados. |
| Chrome no conecta | Lanza `open_chrome` y deja la ventana abierta. |
| Sesión LinkedIn | Celda de primer login o inicia sesión a mano en inglés. |
| `data/run-block` | Revisa LinkedIn y borra el fichero. |
| Estructura de página / sin tarjetas | Comprueba interfaz en inglés; LinkedIn pudo cambiar el DOM. |
| Sin `data/last-shortlist.json` para generar CV | Ejecuta antes una shortlist exitosa. |
| Telegram: una sola variable | Define las dos o ninguna. |

Los mensajes del notebook y del CLI evitan secretos en pantalla. Códigos y capas en [ARCHITECTURE.md](ARCHITECTURE.md).