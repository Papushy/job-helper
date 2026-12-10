# Threat model

Fecha: 2026-12-01 · Revisión: 2026-12-04 · Actualización descriptiva: 2026-12-09 (Telegram, candidatura).

El modelo de amenazas es del autor original. Quien usa este fork no ha revisado sus riesgos ni ha aceptado ninguno.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Cookie de sesión li_at | Perfil .job-helper/ (ignorado) | Da acceso a la cuenta de LinkedIn |
| Token de GitHub, credenciales de Telegram si están activas y, si se activa Langfuse, sus claves | .env (ignorado) | Permite abrir issues/PR, enviar el resumen de la shortlist a Telegram y consultar trazas |
| Perfil, criterios y CV canónico reales | profile.md, criteria.yaml y cv.md (ignorados) | Perfil y criterios para la búsqueda; cv.md alimenta la redacción asistida de candidatura |
| Instantánea de shortlist y borradores de candidatura | data/last-shortlist.json y data/applications/ (ignorados) | Metadatos de la última shortlist exitosa (`generated_at` y por oferta ID, título, empresa, URL y total de encaje) y, si se usa el CLI de generación, los cinco Markdown de borrador por carpeta (CV, cartas y checklist); la descripción íntegra del refetch no se persiste en disco |
| Servicios locales | Ollama (`127.0.0.1:11434` por defecto), Qdrant de la memoria y Langfuse, todos opcionales | Calculan y guardan los vectores de la memoria y las trazas |
| Perfil, descripciones de ofertas y memoria | data/mem0-qdrant, data/mem0_history.db, data/mem0 y data/offer-state.sqlite (ignorados) | Los ficheros de Mem0 y Qdrant existen solo si se usa la memoria: copias del texto original del perfil y de las ofertas evaluadas; las ofertas se bloquean a los 30 días y se suprimen con borrado manual 5 años después del bloqueo; `offer-state.sqlite` guarda solo el ID, el estado y la fecha de marcado, sin descripciones |
| Registro local de incidentes y ejecuciones | data/run-block y data/runs.jsonl (ignorados) | El fichero de bloqueo y el log de ejecuciones nombran la señal de riesgo y su fecha para que la persona revise; no contienen cookies ni secretos |

El almacenamiento de Qdrant (`data/mem0-qdrant`) lo fija `.mem0/docker-compose.yml`; solo la carpeta de Mem0 deriva de `data_dir` (RF-03).

El proyecto no hace copias de seguridad de los ficheros reales (`.env`, `.job-helper/`, `data/`, `output/`, `profile.md`, `criteria.yaml`, `cv.md` y `.langfuse/`) ni incluye mecanismos de restauración. Existen solo en el equipo de quien usa la herramienta y están ignorados por git; el repositorio conserva las plantillas `profile.example.md`, `criteria.example.yaml` y `cv.example.md` para recrear la configuración. El autor original dio por aceptable su pérdida; esa decisión está pendiente para quien usa el fork.

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Local, dueña del equipo | Usar la herramienta para su búsqueda de empleo |
| Scripts del proyecto | Perfil de Chrome y ficheros locales | Recoger y filtrar ofertas |
| Qdrant de la memoria y Langfuse, locales y opcionales | Solo 127.0.0.1 | Guardar los vectores de la memoria y registrar trazas |
| Ollama local | Solo con `OLLAMA_BASE_URL`, por defecto en `127.0.0.1:11434`; con memoria, recibe el texto del perfil y, por oferta evaluada, título y descripción para embeddings; con generación de candidatura (`OLLAMA_CHAT_MODEL`), recibe el CV canónico completo, la descripción refetch de la oferta y metadatos de encaje | Calcular embeddings y redactar borradores sin que salgan de la máquina si la URL es local |
| LinkedIn | Servicio externo de origen de ofertas | Fuente pública de ofertas |
| API de Telegram | Solo si `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` están definidas y no en blanco | Recibe por HTTPS el texto del mensaje de shortlist en el chat configurado |

No hay otros usuarios ni perfiles de acceso: el sistema es de una sola persona, en local, sin servicio remoto ofrecido por el proyecto (`docs/CONSTITUTION.md`, «Alcance»). La transferencia a Telegram es opt-in y no cambia el uso local por defecto.

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones por el texto de las ofertas | Llamadas de Mem0 para los embeddings y descripciones de ofertas | Solo con memoria. Mem0 se llama con `infer=False`: el texto de la oferta no pasa por un modelo de lenguaje al guardar; la puntuación no usa modelos, el código no lee respuestas de modelo y ninguna acción depende de ellas |
| T-02 | Fuga de datos a un tercero por Ollama | Perfil, CV canónico, criterios y ofertas (evaluadas o seleccionadas para candidatura) | Con memoria o generación de candidatura. Ollama corre en local por defecto. La fuga solo existe si `OLLAMA_BASE_URL` apunta a un host ajeno; entonces ese host sería un encargado (DP-10, RGPD 28) que la persona evalúa. Nunca se envía `hiring_contact`; el ID, la empresa, la URL y el total son metadatos locales; telemetría de Mem0 desactivada |
| T-11 | Inyección de instrucciones o alucinaciones en la redacción asistida | CV canónico y descripción de ofertas en el prompt de chat | Solo con generación de candidatura. Reglas de honestidad en el sistema, salida JSON acotada, checklist validado contra secciones del CV canónico; revisión humana obligatoria antes de usar los textos; la puntuación y la shortlist no dependen del modelo |
| T-03 | Envenenamiento de datos | Ofertas recogidas | Recolección acotada: `LinkedInJobSearch` escribe solo en la caja de búsqueda y en la caja de ubicación del filtro, hace clic solo para elegir ubicación y fecha, no hace clic en resultados y no inicia sesión; la ubicación se valida contra el mapa de ids verificados; los filtros son deterministas; la extracción de tarjetas es una función pura del dominio; sin entrenamiento propio |
| T-04 | Robo de cookie o sesión | Perfil Chrome | Perfil dedicado ignorado por git; sin automatización de login; puerto solo en 127.0.0.1 |
| T-05 | Secretos en logs o errores | .env y Langfuse | Mensajes sin cookie ni claves; los errores de la memoria solo llevan el tipo de excepción, sin URL, perfil, descripción ni IDs de ofertas; .env y data/ ignorados; el log de ejecuciones tiene claves cerradas y URL sin consulta ni fragmento, y marcador y origen de la señal sin URLs de frames; `data/run-block` y `data/runs.jsonl` se abren con `open_no_follow`: en macOS y Linux, con `O_NOFOLLOW` y modo 0600; en Windows no se aplica ninguno de los dos, el acceso depende de los permisos de la carpeta y un enlace simbólico se rechaza con una comprobación `islink` previa a la apertura, no atómica; telemetría enmascarada |
| T-06 | Puerto local alcanzable desde la red | CDP, Langfuse y Qdrant de la memoria | Enlace solo a 127.0.0.1 (CDP en el puerto 9222 por defecto y, cuando se usan, Langfuse y Qdrant en `127.0.0.1:6334`); el puerto de CDP se guarda en `data/chrome-port`, ignorado por git, y está abierto mientras Chrome corre con el script |
| T-07 | Seguir navegando tras una señal de riesgo (CAPTCHA, actividad inusual o sesión cerrada) | Cookie de sesión y cuenta de LinkedIn | Freno fail-closed: `detect_risk` clasifica la URL, el título y los frames visibles de la página, sin leer su HTML; descarta los frames de telemetría conocidos antes de comprobar su visibilidad; un frame restante cuenta como visible si no se puede comprobar (RNF-02); no guarda URLs de frames; la recolección llama a `RunBrake.observe` en cada página al cargar, tras desplazar o leer y antes de extraer; RunBrake para la ejecución y escribe data/run-block, y las ejecuciones nuevas se rechazan hasta el borrado manual del fichero; Chrome queda abierto en la página de riesgo hasta que la persona lo cierra |
| T-08 | Copias de descripciones de ofertas más allá del plazo de bloqueo | Qdrant y historial de Mem0 | Solo con memoria. Valores que aplica el código, pendientes de decisión: bloqueo a los 30 días y supresión 5 años después del bloqueo, con la función de borrado manual que describe el README; sin borrado automático en esta versión |
| T-09 | Envío de textos a un destinatario no declarado por la telemetría de Mem0 | Perfil y ofertas evaluadas | Solo con memoria. `MEM0_TELEMETRY` vale `False` antes de crear el cliente, sin depender del entorno de la persona |
| T-10 | Envío del resumen de la shortlist a Telegram | Título, empresa, modalidad, ubicación, puntuación y URL de las ofertas listadas | Finalidad: avisar al terminar la shortlist para revisar ofertas sin el notebook. Base jurídica propuesta del autor: interés legítimo de la búsqueda de empleo (RGPD 6.1.f), detalle en `docs/dpia.md`; quien usa el fork debe revisarla. Solo con las dos variables de Telegram. Activación opt-in; HTTPS a `api.telegram.org`; el formateo solo lee campos de `ScoredOffer`, sin `hiring_contact` ni descripción completa; sin historial del mensaje en disco; errores de envío en log sin token ni chat id; la shortlist se devuelve aunque falle el envío; quien activa el bot evalúa al operador de Telegram (DP-10, RGPD 28) |

La recolección de la shortlist no persiste el contenido de las ofertas: lee las tarjetas de búsqueda, abre el detalle de las aptas con `open_offer` y devuelve una tupla en memoria. El equipo de contratación no se escribe en disco ni entra en el log. La única huella en disco de una apertura es la URL saneada que el freno registra como visita en `data/runs.jsonl`. Con la memoria activada, la shortlist sí guarda la descripción de las ofertas evaluadas en Qdrant y en el historial de Mem0, con bloqueo a los 30 días y supresión 5 años después (T-08); el `hiring_contact` no entra en esos almacenes.

La generación de candidatura es un flujo aparte: lee `data/last-shortlist.json`, vuelve a abrir el detalle en LinkedIn con el freno (`OfferDetailFetcher`), pasa la descripción y metadatos de la oferta solo a Ollama chat en memoria, y escribe los cinco Markdown de borrador bajo `data/applications/<linkedin_id>/`. No envía candidaturas ni usa `hiring_contact` en prompts ni en disco. El refetch y la redacción son locales salvo que `OLLAMA_BASE_URL` apunte a un host remoto (T-02).

Con la memoria activada, T-02 solo se abre si `OLLAMA_BASE_URL` apunta a un host ajeno; el mismo criterio aplica al chat de candidatura. T-10 aplica solo con Telegram activo. T-11 solo con generación de candidatura. T-01 se revisa si Mem0 pasa a inferir, si la puntuación pasa a usar un modelo o si el código empieza a leer su respuesta: el riesgo cambia y hay que reevaluarlo.

## Riesgo residual

La detección de riesgo ya no mira el HTML de la página: una verificación que no aparezca en la URL, en el título ni en un frame visible con marcador de desafío no frena la ejecución. Escribir en la caja de búsqueda y en la caja de ubicación del filtro, y hacer clic en los filtros, puede contar como automatización que las condiciones de uso de LinkedIn no permiten; la aceptación de ese riesgo corresponde a quien usa la herramienta. En Windows queda además la ventana entre la comprobación del enlace simbólico y la apertura del fichero (T-05).

Queda el riesgo de que la sesión de LinkedIn expire o de que cambie el DOM de las páginas de búsqueda y de detalle: la extracción no depende de clases CSS de LinkedIn (las tarjetas se reconocen por `componentkey="job-card-component-ref-<id>"` o por el enlace `/jobs/view/<id>`, con su texto visible; el detalle, los encabezados «Descripción» y «Conoce al equipo de contratación»), pero un cambio de DOM puede dejar la recolección sin tarjetas o el detalle sin textos; una página sin resultados no es un error y la persona debe revisar las primeras ejecuciones. Si LinkedIn cambia sus URL o títulos, los marcadores de riesgo pueden quedar desfasados; el freno es fail-closed y la persona revisa el fichero de bloqueo y el log. Las amenazas de la memoria (T-01, T-02) aplican solo con la memoria activada; T-02 solo con un host de Ollama ajeno.

La aceptación del riesgo residual está pendiente para quien usa la herramienta; la que constaba era del autor original. Los reclutadores mencionados en las ofertas son terceros interesados con un impacto mínimo según el criterio de `docs/dpia.md` (secciones 2 a 4).

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.

Fuente: `src/job_helper/infrastructure/browser/chrome_session.py`, `open_chrome.py`, `session_policy.py`, `risk_signal.py`, `run_brake.py`, `run_block.py`, `run_log.py`, `no_follow.py`, `search_url.py`, `job_card.py`, `offer_detail.py`, `linkedin_jobs.py`, `offer_detail_fetcher.py`, `src/job_helper/infrastructure/ai/semantic_memory.py`, `ollama_chat_generator.py`, `chat_settings.py`, `offer_state.py`, `src/job_helper/infrastructure/notifications/telegram_notifier.py`, `telegram_settings.py`, `disabled_notifier.py`, `src/job_helper/application/build_daily_shortlist.py`, `generate_application_documents.py`, `shortlist_notifier.py`, `src/job_helper/bootstrap/list_daily_shortlist.py`, `generate_application_documents.py`, `offer_state_store.py`; `.env.example`; `.langfuse/docker-compose.yml`; `.mem0/docker-compose.yml`; `README.md`; `.gitignore`; entrevista (2026-12-01).
