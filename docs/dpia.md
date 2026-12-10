# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-01 · Revisión del análisis: 2026-12-03 · Actualización descriptiva: 2026-12-09.

> Este análisis es del autor original del proyecto. Quien usa este fork no lo ha revisado: la base jurídica, las consultas legales, los plazos, las revisiones de riesgo y la aceptación del riesgo residual no son decisiones suyas. Las actualizaciones del 2026-12-09 describen la notificación opcional en Telegram y la generación opcional de borradores de candidatura con Ollama chat; no revalidan las conclusiones del autor ni sustituyen la revisión de quien usa la herramienta.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona que configura y usa el proyecto y las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que los mencionan se tratan como datos personales de terceros (consulta legal del autor original, respondida el 2026-12-02). No se tratan datos de menores de 14 años.
- **Categorías especiales:** no.
- **Encargados:** ninguno para los embeddings de la memoria semántica mientras Ollama corre en local, sin transferencia a terceros. Un host remoto en `OLLAMA_BASE_URL` sería un encargado que la persona responsable debe evaluar (RGPD 28). Con Telegram activo, el operador de la API de Telegram recibe el mensaje de resumen; quien configura el bot lo evalúa (RGPD 28).
- **Estado de la DPIA:** análisis del autor original, hecho el 2026-12-02 y revisado el 2026-12-03, con una revalidación del 2026-12-04 sin revisar. Quien usa este fork no lo ha revisado. El historial está al final de este documento.

## 1. Descripción del tratamiento y sus fines

La finalidad es recoger, filtrar y puntuar ofertas de LinkedIn para una persona, en su propio equipo, con Windows o macOS. La puntuación es determinista y valora ofertas contra el perfil; no toma decisiones sobre personas ni las perfila. El perfil se guarda en un fichero local ignorado por git. El tratamiento incluye el detalle de oferta: `extract_offer_detail` saca el texto visible de la descripción y de la sección «Conoce al equipo de contratación», que trae nombres y cargos de reclutadores —datos personales de terceros, de fuente pública y con carácter profesional—.

El tratamiento incluye también la shortlist diaria y una memoria semántica opcional, que se activa con `OLLAMA_BASE_URL`. Sin ella no se calculan embeddings ni se crean los ficheros de Mem0 o Qdrant. Con ella, el flujo de datos es este:

- A Ollama, que corre en el equipo de la persona, van el texto del perfil, el título y la descripción de cada oferta evaluada para calcular los embeddings. No hay envío a un encargado ni a subencargados por este concepto. Mem0 se llama sin inferencia (`infer=False`). El contacto de contratación no se envía.
- El ID de LinkedIn, la empresa, la URL y el total de encaje de cada oferta no se envían a la API: se guardan como metadatos locales en Mem0, en Qdrant (`data/mem0-qdrant`) y en el historial de Mem0 (`data/mem0_history.db`). La configuración de Mem0 queda en `data/mem0`. Qdrant escucha solo en `127.0.0.1`. El almacenamiento de Qdrant lo fija `.mem0/docker-compose.yml` (`../data/mem0-qdrant`); solo la carpeta de Mem0 deriva de `data_dir`.
- La telemetría de Mem0 está desactivada: `MEM0_TELEMETRY` vale `False` antes de crear el cliente, sin depender del entorno de la persona.
- `data/offer-state.sqlite` guarda solo el ID de LinkedIn, el estado de cada oferta (`visto`, `rechazado` o `aplicado`) y la fecha de marcado en UTC.

Notificación opcional en Telegram, con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` definidas y no en blanco:

- **Finalidad:** avisar a la persona usuaria en su chat de Telegram cuando la shortlist diaria termina bien, para revisar las ofertas sin abrir el notebook.
- **Base jurídica (propuesta del autor original, sin revisión del fork):** interés legítimo de la búsqueda de empleo de la persona usuaria (RGPD 6.1.f), alineada con la finalidad principal del proyecto.
- **Transferencia:** tras una shortlist exitosa, un POST HTTPS a `api.telegram.org` envía un texto con, por cada oferta listada, título, empresa, modalidad, ubicación si existe, puntuación total de encaje y URL; si la lista queda vacía, un aviso breve. No se envían `hiring_contact`, la descripción completa ni el texto del perfil. No se persiste el mensaje en disco.
- **Sin variables:** no hay llamada a Telegram y el flujo local no cambia.

Generación opcional de documentos de candidatura (`python -m job_helper.bootstrap.generate_application_documents`), distinta de la shortlist y de la memoria de embeddings:

- **Finalidad:** redactar borradores de CV adaptado y cartas en español e inglés, más un checklist de honestidad, para ofertas de la última instantánea de shortlist (`data/last-shortlist.json`), con revisión humana antes de usarlos. No envía candidaturas ni genera PDF.
- **Activación:** exige `OLLAMA_BASE_URL` y `OLLAMA_CHAT_MODEL` en el entorno (ver `.env.example`); puede coexistir con la memoria semántica u operar sin embeddings.
- **Flujo:** por cada oferta seleccionada (posiciones 1–5 o ID de LinkedIn en la instantánea), el código vuelve a leer el detalle en LinkedIn con el freno, toma la descripción visible y llama a Ollama chat con el CV canónico completo (`cv.md`), la descripción y metadatos de la oferta (título, empresa, total de encaje). El contacto de contratación no se envía al modelo.
- **Persistencia:** cinco ficheros Markdown por oferta en `data/applications/<linkedin_id>/` (CV adaptado y cartas en ES/EN más `honesty-checklist.md`), hasta borrado manual. La descripción del refetch solo va a Ollama chat en memoria; no se guarda como fichero aparte. La instantánea `data/last-shortlist.json` guarda `generated_at` y, por oferta, ID de LinkedIn, título, empresa, URL y total de encaje.
- **Encargados:** ninguno mientras Ollama corre en local sin transferencia a terceros. Un host remoto en `OLLAMA_BASE_URL` sería un encargado que la persona responsable debe evaluar (RGPD 28), igual que para embeddings.

Plazos de conservación:

- Con memoria, el texto original de cada oferta evaluada, en Qdrant y en el historial de Mem0, lleva `saved_at` (fecha de guardado en UTC, metadato local para aplicar el bloqueo y la supresión). El código aplica un bloqueo a los 30 días, solo a efectos de conservación, y la supresión 5 años después del bloqueo, con la función de borrado manual del README. El autor original tomó los 5 años como criterio general de prescripción de acciones personales (CL-01). Los dos plazos están pendientes de decisión de quien usa la herramienta. No hay borrado automático.
- El texto del perfil en la memoria se reemplaza en cada ejecución.
- `hiring_contact` vive solo en memoria durante la ejecución: no se escribe en disco, no entra en la memoria, en el estado, en los errores ni en el log.
- Las URLs de las ofertas abiertas quedan solo como visitas saneadas registradas por el freno en `data/runs.jsonl`, que también recoge cada ejecución de la shortlist.
- La recolección escribe en LinkedIn la consulta y la ubicación que salen de `criteria.yaml`: los roles y la modalidad en la caja de búsqueda, y la ubicación en su filtro. Son los mismos datos que antes iban en la URL. No se recoge ningún campo nuevo, y la fecha se aplica con clics en el filtro de fecha.
- Si una versión futura persiste `hiring_contact`, la conservación y el aviso del art. 14.5.b se reevalúan antes de ese cambio.
- `profile.md` y `criteria.yaml` se conservan en la máquina de la persona hasta que los edita o borra a mano, sin borrado automático.
- El log de ejecuciones (`data/runs.jsonl`), el fichero de bloqueo (`data/run-block`) y el estado con su fecha de marcado (`data/offer-state.sqlite`) se conservan en `data/`, ignorado por git, hasta que la persona los borra a mano.
- Las trazas de Langfuse, si se activa (es opcional), se conservan 30 días.
- Los borradores bajo `data/applications/` y la instantánea `data/last-shortlist.json` se conservan en `data/` hasta que la persona los borra a mano; no hay borrado automático.
- `cv.md` se conserva en la raíz del proyecto, ignorado por git, hasta que la persona lo edita o borra.

## 2. Necesidad y proporcionalidad

Base jurídica propuesta por el autor original: interés legítimo (RGPD 6.1.f). La exención de actividad estrictamente personal (RGPD 2.2.c) no ampara el tratamiento: el criterio del TJUE en C-212/13 y C-101/01 no la extiende a la búsqueda de empleo cuando hay datos de terceros. Los nombres del equipo de contratación son datos de terceros. El test de tres partes del considerando 47 se documenta aquí:

- **Interés:** real y lícito — la búsqueda de empleo de la propia persona, finalidad personal declarada en `docs/CONSTITUTION.md`.
- **Necesidad:** saber quién contrata antes de decidir si se visita un perfil aporta a esa búsqueda y no hay medio menos invasivo dentro de la herramienta para obtener el mismo dato de la oferta.
- **Equilibrio:** el impacto sobre los reclutadores es mínimo: dato profesional de una oferta pública, tratamiento local en la máquina de la persona, sin difusión, sin perfilado ni decisiones sobre esas personas. El contacto de contratación solo vive en memoria y no se persiste. El título y la descripción de la oferta, que pueden mencionar al equipo, los procesa, solo con la memoria activada, Ollama en local; el ID, la empresa, la URL y el total se guardan como metadatos locales. Lo guardado en Qdrant y en el historial local se bloquea a los 30 días y se suprime con borrado manual 5 años después del bloqueo. La información al interesado se presta por el cauce del RGPD 14.5.b: informar individualmente a cada reclutador es un esfuerzo desproporcionado; el aviso publicado en el README, sección «Aviso a equipos de contratación», sustituye la notificación individual y mantiene el equilibrio. La exención decae si `hiring_contact` llega a persistirse.

Los datos se guardan en local y los ficheros reales están fuera de git; el puerto de depuración y, cuando se usan, los de Langfuse y del Qdrant de la memoria escuchan solo en 127.0.0.1.

Proporcionalidad de los embeddings, con la memoria activada: Ollama recibe el texto del perfil, el título y la descripción, que son lo necesario para los embeddings, y los procesa en local. El contacto de contratación no se envía, y las señales de confianza y el tamaño de empresa tampoco: solo sirven para la puntuación local. Si `OLLAMA_BASE_URL` apunta a otro host, el tratamiento deja de ser local y quien lo configura evalúa el encargo (RGPD 28.3) y las garantías de transferencia (RGPD 44–46) antes de usarlo con datos reales.

Proporcionalidad de Telegram, solo si está activo: el mensaje resume la shortlist con los campos que la persona ya ve en el notebook, sin descripción ni contacto de contratación; la activación es opt-in (RGPD 25). Quien configura el bot evalúa al operador de Telegram y las garantías aplicables a la transferencia internacional que pueda implicar el servicio (RGPD 44–46), antes de usar credenciales reales.

Proporcionalidad de la redacción asistida, solo si se ejecuta el CLI de candidatura: Ollama recibe el CV canónico, la descripción actual de la oferta y metadatos necesarios para adaptar el texto; no recibe el contacto de contratación ni envía candidaturas. Los borradores exigen revisión humana y un checklist enlazado a secciones del CV. Si `OLLAMA_BASE_URL` apunta a otro host, quien lo configura evalúa el encargo (RGPD 28.3) y las garantías de transferencia (RGPD 44–46) antes de usar datos reales.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger más campos de los necesarios del perfil | baja | media | DP-01, RGPD 5 |
| Exponer la cookie de sesión o secretos en registros | baja | alta | DP-11, RGPD 32 |
| Conservar el perfil y los criterios locales sin borrado automático | media | media | DP-01, RGPD 5 |
| Añadir puntuación o ranking sin revisar impacto | media | media | DP-14, RGPD 35 |
| Recoger nombres de terceros del equipo de contratación sin informarles individualmente | media | baja | DP-06, DP-01, RGPD 14, RGPD 5 |
| Configurar `OLLAMA_BASE_URL` hacia un host ajeno, que enviaría datos personales a un encargado sin contrato de encargo | baja | media | DP-10, RGPD 28 |
| Conservar descripciones de ofertas en Qdrant y en el historial de Mem0 más de 30 días | media | baja | DP-01, RGPD 5.1.e |
| Enviar telemetría de Mem0 a un destinatario no declarado | baja | media | DP-10, RGPD 28.3 |
| Revelar cuándo la persona actuó sobre una oferta: `marked_at` guarda la fecha de `rechazado` y `aplicado`, que sí son acciones de la persona; la de `visto` la escribe la shortlist al evaluar la oferta | media | baja | DP-01, RGPD 5 |
| Activar Telegram y enviar el resumen de la shortlist sin evaluar al operador ni las garantías de transferencia | baja | media | DP-10, RGPD 28, RGPD 44–46 |
| Configurar `OLLAMA_BASE_URL` remoto para redacción de candidatura sin evaluar encargo ni transferencia | baja | media | DP-10, RGPD 28, RGPD 44–46 |
| Textos de candidatura incorrectos o inflados por el modelo de chat | media | media | DP-14, RGPD 35 |

La puntuación valora ofertas contra el perfil; no valora personas, así que DP-08 no aplica.

Los interesados son la persona que configura y usa el proyecto y los reclutadores mencionados en las ofertas. Probabilidad y gravedad son una valoración orientativa: para la persona, sobre su propia situación; para los reclutadores, un impacto bajo porque el dato es profesional, público en su fuente, tratado en local, sin difusión, sin perfilado y solo en memoria.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Campos de más | Solo los campos que pide la rúbrica; plantillas ficticias versionadas; el log de ejecuciones recoge solo las claves de su contrato y la URL sin consulta ni fragmento | revisar |
| Cookie o secretos en registros | .env, .job-helper/ y data/ ignorados; errores sin valores de cookie; el log de ejecuciones solo recoge la señal con su marcador y su origen, fechas, límites, URLs saneadas, avisos y el resultado final; el fichero de bloqueo solo recoge señal y fecha | implementado en chrome_session.py, run_brake.py, run_block.py, run_log.py y no_follow.py; la protección de los ficheros por plataforma está en `docs/security.md`, T-05 |
| Conservación sin borrado automático | Valores que aplica el código, pendientes de decisión (sección 1): bloqueo a los 30 días y supresión 5 años después del bloqueo para las descripciones en Qdrant y en el historial de Mem0, con borrado manual según el README; la persona borra los demás ficheros locales a mano cuando deja de buscar | documentado; borrado manual |
| Puntuación sin revisar | Puntuación determinista (`score_offer`), sin modelo ni azar y sin valoración de personas. Repetir la DPIA al añadir un modelo que puntúe | implementado en fit_score.py; revisado con la shortlist |
| Embeddings en un host ajeno | Los embeddings se calculan con Ollama en local (`127.0.0.1:11434` por defecto); el ID, la empresa, la URL y el total son metadatos locales; sin `OLLAMA_BASE_URL` no se calcula nada; si la URL apunta a otro host, la persona evalúa el encargo antes de usarlo con datos reales | implementado en semantic_memory.py y daily_shortlist.py |
| Historial y vectores fuera de control | Solo con memoria: Qdrant en `127.0.0.1:6334` con datos en `data/mem0-qdrant`; historial en `data/mem0_history.db`; configuración de Mem0 en `data/mem0` por `MEM0_DIR`; `data/` ignorada por git | implementado en semantic_memory.py y .mem0/docker-compose.yml |
| Datos de terceros del equipo de contratación | Del detalle solo se extraen descripción, contacto, señales y tamaño (`extract_offer_detail`), sin imágenes ni otras secciones; `hiring_contact` vive solo en memoria, sin persistencia, y no entra en la memoria, el estado, los errores ni el log; fixtures de tests con datos ficticios; aviso publicado en el README (RGPD 14.5.b) | implementado en offer_detail.py y linkedin_jobs.py; documentado en el README y en la sección 2 |
| Fecha de marcado que revela el comportamiento de la persona | El registro guarda solo el estado y la fecha en UTC, sin campos adicionales. La fecha de `visto` la escribe la shortlist al evaluar la oferta, y la de `rechazado` y `aplicado` la escribe el adaptador al llamar a los atajos. Todas siguen el plazo del estado, se borran a mano con `data/offer-state.sqlite`, ninguna lectura del código las usa ni las envía fuera de la máquina, y `data/` está ignorada por git | implementado en offer_state.py; borrado manual |
| Resumen de shortlist en Telegram | Opt-in con dos variables; solo campos de `ScoredOffer` en el mensaje; HTTPS; sin historial en disco; fallo de envío en log sin secretos; la shortlist se devuelve igual; documentado en README y en este documento; evaluación del operador a cargo de quien activa el bot | implementado en `infrastructure/notifications/`; documentado |
| Redacción asistida de candidatura | CLI aparte; `hiring_contact` fuera del prompt y de los artefactos; reglas de honestidad y checklist validado contra secciones del CV; revisión humana; borrado manual en `data/applications/`; Ollama local por defecto; documentado en README, `docs/security.md` y este documento | implementado en `generate_application_documents`, `ollama_chat_generator.py` y `offer_detail_fetcher.py`; documentado |

El autor original asignó la revisión de las medidas a la persona responsable. Quien activa Telegram tiene pendiente revisar este flujo y las garantías del servicio. Los reclutadores son terceros interesados con un impacto mínimo según la sección 3.

## Registro local de trazas

- **Monitoreo local de trazas:** opcional. job-helper no lo necesita; se activa en cada copia con `setup-langfuse`.
- **Dónde se guardan, si se activa:** contenedores locales bajo `.langfuse/`, enlazados solo a 127.0.0.1.
- **Retención documentada:** 30 días; `reset --drop-data` borra los datos locales de inmediato, tras confirmación.
- **Ámbito y acceso:** solo quien lo activa, en su máquina; sin telemetría anónima del producto.
- **Revisión y borrado anticipado:** corresponden a quien lo activa, con `setup-langfuse reset --drop-data`.

## Revisión

Quien usa la herramienta tiene pendiente revisar esta evaluación, que debe repetirse antes de cambiar el proveedor de embeddings o apuntarlo a un host ajeno, usar Ollama chat de candidatura contra un host ajeno, activar o ampliar el envío a Telegram u otro canal externo, añadir un modelo que puntúe ofertas, persistir `hiring_contact`, automatizar el envío de candidaturas o añadir cualquier otro tratamiento de datos personales.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.

## Historial de revisiones

- **2026-12-01:** evaluación inicial, con la entrevista con la persona responsable. Base jurídica, finalidad, medidas y plazos de las secciones 1 a 4 de la versión inicial.
- **2026-12-02:** revisión de la primera versión. La persona responsable cerró los huecos y dio por revisadas las medidas. La única interesada era ella.
- **2026-12-02:** revalidación al entrar los reclutadores como terceros. Se añadieron la categoría de interesados, el test de tres partes de la sección 2, el riesgo y la medida de las secciones 3 y 4, y el aviso del art. 14.5.b en el README. La premisa inicial, «responsable e interesado coinciden y no hay derechos de terceros en juego», quedó corregida: los nombres del equipo de contratación son datos de terceros. Consulta legal respondida con las fuentes CELEX 32016R0679, 62013CJ0212, 62016CJ0434 y 62001CJ0101.
- **2026-12-03:** revalidación al entrar la shortlist diaria, la API de OpenCode y la memoria semántica. Las secciones 1 a 4 se revisaron. Consultas legales respondidas sobre el encargo y la conservación del texto de ofertas en la memoria; la verificación del contrato de encargo sigue pendiente.
- **2026-12-03:** revalidación al añadir los estados `rechazado` y `aplicado` con su fecha de marcado. El plazo no cambia con los estados nuevos.
- **2026-12-04:** revalidación al cambiar la recolección. La búsqueda escribe la consulta y la ubicación en LinkedIn y hace clic en los filtros, en lugar de construir URLs. Los datos que salen de la máquina, su destino y las medidas no cambian; la base jurídica, los plazos y la conclusión no cambian. Pendiente de revisión por la persona responsable.
- **2026-12-09:** revalidación al sustituir la API de OpenCode por embeddings locales de Ollama. Los embeddings dejan de salir de la máquina: se retiran el encargado, los subencargados y la verificación del contrato de encargo, y queda como riesgo que `OLLAMA_BASE_URL` apunte a un host ajeno. Conservación y metadatos locales sin cambios.
- **2026-12-09:** actualización descriptiva al añadir notificación opcional en Telegram tras la shortlist. Se documentan finalidad, minimización de campos, HTTPS, ausencia de historial en disco y evaluación del operador por quien activa el bot. La base jurídica del envío sigue la del proyecto; quien usa el fork debe revisarla junto con el resto de la DPIA.
- **2026-12-09:** actualización descriptiva al añadir generación opcional de borradores de candidatura con Ollama chat. Se documentan CV canónico, refetch con freno, campos enviados al modelo, artefactos en `data/applications/`, conservación manual y ausencia de envío de candidaturas. No revalida la DPIA del autor.

Fuentes: `docs/CONSTITUTION.md`, sección «Datos personales»; `README.md`; `.env.example`; `.gitignore`; `.langfuse/docker-compose.yml`; `.mem0/docker-compose.yml`; `src/job_helper/domain/deduplication.py`, `src/job_helper/domain/offer_detail.py`, `src/job_helper/domain/application_artifacts.py`, `src/job_helper/domain/generate_application.py`, `src/job_helper/domain/search_url.py`, `src/job_helper/domain/risk_signal.py`, `src/job_helper/application/run_brake.py`, `src/job_helper/application/build_daily_shortlist.py`, `src/job_helper/application/generate_application_documents.py`, `src/job_helper/application/offer_state_store.py`, `src/job_helper/application/shortlist_notifier.py`, `src/job_helper/infrastructure/storage/run_block.py`, `src/job_helper/infrastructure/storage/run_log.py`, `src/job_helper/infrastructure/storage/no_follow.py`, `src/job_helper/infrastructure/storage/shortlist_snapshot.py`, `src/job_helper/infrastructure/storage/application_artifacts.py`, `src/job_helper/infrastructure/storage/canonical_cv.py`, `src/job_helper/domain/job_card.py`, `src/job_helper/application/purge_old_offers.py`, `src/job_helper/infrastructure/browser/linkedin_jobs.py`, `src/job_helper/infrastructure/browser/offer_detail_fetcher.py`, `src/job_helper/infrastructure/browser/open_chrome.py`, `src/job_helper/infrastructure/ai/semantic_memory.py`, `src/job_helper/infrastructure/ai/ollama_chat_generator.py`, `src/job_helper/infrastructure/ai/chat_settings.py`, `src/job_helper/infrastructure/ai/offer_state.py`, `src/job_helper/infrastructure/notifications/telegram_notifier.py`, `telegram_settings.py`, `src/job_helper/bootstrap/daily_shortlist.py`, `src/job_helper/bootstrap/list_daily_shortlist.py`, `src/job_helper/bootstrap/generate_application_documents.py`; entrevista (2026-12-01); consultas legales respondidas (2026-12-02 y 2026-12-03).
