<!-- setup-compliance sha256=04fa6c289e93fb9561df5f3065664f49835f4614dfc63653eeda2d3b64726172 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-01 · Revisión: 2026-12-03.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona que configura y usa el proyecto y, desde la issue #18, las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que los mencionan se tratan como datos personales de terceros (respuesta CL-01, 2026-12-02). No se tratan datos de menores de 14 años.
- **Categorías especiales:** no.
- **Encargados:** la API de OpenCode, para los embeddings de la memoria semántica (RGPD 28). Subencargados: OpenAI para los embeddings, y los que la API declare.
- **Estado de la DPIA:** hecha (2026-12-02), revalidada (2026-12-02) por la issue #18 al entrar los reclutadores como terceros, y revalidada (2026-12-03) por la issue #20 al entrar la API de OpenCode y la memoria semántica, y revalidada (2026-12-03) al añadir los estados rechazado y aplicado con su fecha de marcado.

Fuente: docs/CONSTITUTION.md, sección «Datos personales»; issue #18 (CL-01, 2026-12-02); issue #20 (CL-02 y CL-03, respondidas)

## 1. Descripción del tratamiento y sus fines

La finalidad es recoger, filtrar y puntuar ofertas de LinkedIn para una persona, en su propio Mac. La puntuación es determinista y valora ofertas contra el perfil; no toma decisiones sobre personas ni las perfila (RF-23). El perfil se guarda en un fichero local ignorado por git. Desde la issue #18 el tratamiento incluye el detalle de oferta: `extract_offer_detail` saca el texto visible de la descripción y de la sección «Conoce al equipo de contratación», que trae nombres y cargos de reclutadores —datos personales de terceros, de fuente pública y con carácter profesional—.

Desde la issue #20 el tratamiento incluye la shortlist diaria y una memoria semántica. El flujo de datos es este:

- A la API de OpenCode, que actúa como encargada para los embeddings, van el texto del perfil, el título y la descripción de cada oferta evaluada. El chat no recibe ese texto al guardar (`infer=False`, RF-26). El contacto de contratación no se envía.
- El ID de LinkedIn, la empresa, la URL y el total de encaje de cada oferta no se envían a la API: se guardan como metadatos locales en Mem0, en Qdrant (`data/mem0-qdrant`) y en el historial de Mem0 (`data/mem0_history.db`) (RF-11, RF-24). La configuración de Mem0 queda en `data/mem0` (RF-28). Qdrant escucha solo en `127.0.0.1`.
- La telemetría de Mem0 está desactivada: `MEM0_TELEMETRY` vale `False` antes de crear el cliente, sin depender del entorno de la persona (RF-25).
- `data/offer-state.sqlite` guarda solo el ID de LinkedIn, el estado de cada oferta (`visto`, `rechazado` o `aplicado`) y la fecha de marcado en UTC.

Plazos de conservación:

- El texto original de cada oferta evaluada, en Qdrant y en el historial de Mem0, se conserva 30 días. No hay borrado automático; la persona los borra a mano con los pasos del README (RF-17, RF-18, CL-03).
- El texto del perfil en la memoria se reemplaza en cada ejecución.
- `hiring_contact` vive solo en memoria durante la ejecución: no se escribe en disco, no entra en la memoria, en el estado, en los errores ni en el log (RF-15, RF-20).
- Las URLs de las ofertas abiertas quedan solo como visitas saneadas registradas por el freno en `data/runs.jsonl`, que también recoge cada ejecución de la shortlist (RF-22).
- Si una versión futura persiste `hiring_contact`, la conservación y el aviso del art. 14.5.b se reevalúan antes de ese cambio.
- `profile.md` y `criteria.yaml` se conservan en la máquina de la persona hasta que los edita o borra a mano, sin borrado automático.
- El log de ejecuciones (`data/runs.jsonl`), el fichero de bloqueo (`data/run-block`) y el estado con su fecha de marcado (`data/offer-state.sqlite`) se conservan en `data/`, ignorado por git, hasta que la persona los borra a mano. El plazo no cambia con los estados nuevos.
- Las trazas de Langfuse se conservan 30 días.

Fuente: entrevista (2026-12-01), README.md, .env.example, .gitignore, src/job_helper/domain/deduplication.py, src/job_helper/application/run_brake.py, src/job_helper/infrastructure/storage/run_block.py, src/job_helper/infrastructure/storage/run_log.py, .langfuse/docker-compose.yml; issue #18: src/job_helper/domain/offer_detail.py, src/job_helper/infrastructure/browser/linkedin_jobs.py (2026-12-02); issue #20: src/job_helper/application/build_daily_shortlist.py, src/job_helper/infrastructure/ai/semantic_memory.py, src/job_helper/infrastructure/ai/offer_state.py, src/job_helper/application/offer_state_store.py, src/job_helper/bootstrap/daily_shortlist.py, .mem0/docker-compose.yml (2026-12-03)

## 2. Necesidad y proporcionalidad

Base jurídica decidida: interés legítimo (RGPD 6.1.f). La exención de actividad estrictamente personal (RGPD 2.2.c) no ampara el tratamiento: el criterio del TJUE en C-212/13 y C-101/01 no la extiende a la búsqueda de empleo cuando hay datos de terceros. La premisa original «responsable e interesado coinciden y no hay derechos de terceros en juego» queda corregida por la issue #18: los nombres del equipo de contratación son datos de terceros. El test de tres partes del considerando 47 se documenta aquí:

- **Interés:** real y lícito — la búsqueda de empleo de la propia persona, finalidad personal declarada en docs/CONSTITUTION.md.
- **Necesidad:** saber quién contrata antes de decidir si se visita un perfil aporta a esa búsqueda y no hay medio menos invasivo dentro de la herramienta para obtener el mismo dato de la oferta.
- **Equilibrio:** el impacto sobre los reclutadores es mínimo: dato profesional de una oferta pública, tratamiento local en la máquina de la persona, sin difusión, sin perfilado ni decisiones sobre esas personas. El contacto de contratación solo vive en memoria y no se persiste. El título y la descripción de la oferta, que pueden mencionar al equipo, se envían a la API de OpenCode como encargada; el ID, la empresa, la URL y el total se guardan como metadatos locales. Todo ello se conserva 30 días en Qdrant y en el historial local, con borrado manual. La información al interesado se presta por el cauce del RGPD 14.5.b: informar individualmente a cada reclutador es un esfuerzo desproporcionado; el aviso publicado en README.md, sección «Aviso a equipos de contratación», sustituye la notificación individual y mantiene el equilibrio. La exención decae si `hiring_contact` llega a persistirse.

Los datos se guardan en local y los ficheros reales están fuera de git; los puertos de depuración, de Langfuse y de Qdrant de la memoria escuchan solo en 127.0.0.1.

Proporcionalidad de la API de OpenCode: se envía el texto del perfil, el título y la descripción, que son lo necesario para los embeddings. El contacto de contratación no se envía, y las señales de confianza y el tamaño de empresa no se envían: solo sirven para la puntuación local. La verificación del contrato de encargo sigue pendiente (CL-02): antes de usar datos reales, la persona confirma el contenido del RGPD 28.3, los subencargados (OpenAI para los embeddings y los que la API declare) y la ubicación o garantías de transferencia (RGPD 44–46). La implementación y las pruebas con datos ficticios no esperan a esa verificación.

Fuente: docs/CONSTITUTION.md, .gitignore, README.md, .env.example, entrevista (2026-12-01); issue #18: CL-01 (legal-advisor, 2026-12-02; EUR-Lex CELEX 32016R0679, 62013CJ0212, 62016CJ0434, 62001CJ0101)

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger más campos de los necesarios del perfil | baja | media | DP-01, RGPD 5 |
| Exponer la cookie de sesión o secretos en registros | baja | alta | DP-11, RGPD 32 |
| Conservar el perfil y los criterios locales sin borrado automático | media | media | DP-01, RGPD 5 |
| Añadir puntuación o ranking sin revisar impacto | media | media | DP-14, RGPD 35 |
| Recoger nombres de terceros del equipo de contratación sin informarles individualmente | media | baja | DP-06, DP-01, RGPD 14, RGPD 5 |
| Enviar datos personales a un encargado (API de OpenCode) sin contrato de encargo verificado | media | media | DP-10, RGPD 28 |
| Conservar descripciones de ofertas en Qdrant y en el historial de Mem0 más de 30 días | media | baja | DP-01, RGPD 5.1.e |
| Enviar telemetría de Mem0 a un destinatario no declarado | baja | media | DP-10, RGPD 28.3 |
| Revelar cuándo la persona actuó sobre una oferta: `marked_at` guarda la fecha de `rechazado` y `aplicado`, que sí son acciones de la persona; la de `visto` la escribe la shortlist al evaluar la oferta | media | baja | DP-01, RGPD 5 |

Fuente: entrevista (2026-12-01), README.md, .gitignore, docs/CONSTITUTION.md; issue #18 (2026-12-02)

La puntuación valora ofertas contra el perfil; no valora personas, así que DP-08 no aplica (RF-23).

Los interesados son la persona que configura y usa el proyecto y, desde la issue #18, los reclutadores mencionados en las ofertas. Probabilidad y gravedad son una valoración orientativa: para la persona, sobre su propia situación; para los reclutadores, un impacto bajo porque el dato es profesional, público en su fuente, tratado en local, sin difusión, sin perfilado y solo en memoria.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Campos de más | Solo los campos que pide la rúbrica; plantillas ficticias versionadas; el log de ejecuciones recoge solo las claves de su contrato y la URL sin consulta ni fragmento | revisar |
| Cookie o secretos en registros | .env, .job-helper/ y data/ ignorados; errores sin valores de cookie; el log de ejecuciones solo recoge señal, fechas, límites, URLs saneadas y el resultado final; el fichero de bloqueo solo recoge señal y fecha | implementado en chrome_session.py, run_brake.py, run_block.py y run_log.py |
| Conservación sin borrado automático | Plazos documentados en la sección 1: 30 días para las descripciones en Qdrant y en el historial de Mem0, con borrado manual según el README (RF-17, RF-18, RF-24); la persona borra los demás ficheros locales a mano cuando deja de buscar | documentado; borrado manual |
| Puntuación sin revisar | Puntuación determinista (`score_offer`), sin modelo ni azar y sin valoración de personas (RF-02, RF-23). Repetir la DPIA al añadir un modelo que puntúe | implementado en fit_score.py; revisado en la issue #20 |
| Envío a la API de OpenCode | Se envían solo el texto del perfil, el título y la descripción (RF-15, RF-16); el ID, la empresa, la URL y el total son metadatos locales; el encargo se verifica antes de usar datos reales (CL-02) | implementado en semantic_memory.py y build_daily_shortlist.py; verificación pendiente |
| Historial y vectores fuera de control | Qdrant en `127.0.0.1:6334` con datos en `data/mem0-qdrant`; historial en `data/mem0_history.db`; configuración de Mem0 en `data/mem0` por `MEM0_DIR` (RF-28); `data/` ignorada por git (RF-11, RF-24, RNF-05) | implementado en semantic_memory.py y .mem0/docker-compose.yml |
| Datos de terceros del equipo de contratación | Del detalle solo se extraen descripción, contacto, señales y tamaño (`extract_offer_detail`), sin imágenes ni otras secciones; `hiring_contact` vive solo en memoria, sin persistencia, y no entra en la memoria, el estado, los errores ni el log; fixtures de tests con datos ficticios; aviso publicado en README.md (RGPD 14.5.b) | implementado en offer_detail.py y linkedin_jobs.py; documentado en README.md y sección 2 |
| Fecha de marcado que revela el comportamiento de la persona | El registro guarda solo el estado y la fecha en UTC, sin campos adicionales. La fecha de `visto` la escribe la shortlist al evaluar la oferta, y la de `rechazado` y `aplicado` la escribe el adaptador al llamar a los atajos. Todas siguen el plazo del estado, se borran a mano con `data/offer-state.sqlite`, ninguna lectura del código las usa ni las envía a la API, y `data/` está ignorada por git | implementado en offer_state.py; borrado manual |

Fuente: chrome_session.py, run_brake.py, run_block.py, run_log.py, .gitignore, entrevista (2026-12-01), revisión de la PR #13 (2026-12-02); issue #18: offer_detail.py, linkedin_jobs.py, README.md (2026-12-02); issue #20: fit_score.py, semantic_memory.py, offer_state.py, .mem0/docker-compose.yml (2026-12-03)

La persona responsable, que al cerrar los huecos de este documento en la PR #13 (2026-12-02) era la única interesada, da por revisadas estas medidas. La issue #18 revalidó la evaluación el 2026-12-02 al entrar los reclutadores como terceros: se añadieron la categoría de interesados, el test de tres partes de la sección 2, el riesgo y la medida de las secciones 3 y 4, y el aviso del art. 14.5.b publicado en README.md. La issue #20 revisó las secciones 1 a 4 al entrar la shortlist, la API de OpenCode y la memoria semántica: las respuestas CL-02 y CL-03 están respondidas; la verificación del contrato de encargo (CL-02) sigue pendiente antes de usar datos reales.

## Registro local de trazas

- **Monitoreo local de trazas:** Langfuse v4.90.0 activado con setup-langfuse; hooks y plugin de OpenCode registrados.
- **Dónde se guardan:** contenedores locales bajo .langfuse/ (Langfuse, Langfuse worker, ClickHouse 25.12, Postgres 17.12, Redis 7.4.12 y MinIO), enlazados solo a 127.0.0.1.
- **Retención documentada:** 30 días; `reset --drop-data` borra los datos locales de inmediato, tras confirmación de la persona; no quedan datos tras el reset.
- **Ámbito y acceso:** solo la persona en su máquina; las trazas no salen del equipo; sin telemetría anónima del producto.
- **Revisión y borrado anticipado:** la persona que configura el proyecto revisa las trazas; el borrado anticipado se hace con `setup-langfuse reset --drop-data`.

Fuente: .env, .env.example, .langfuse/docker-compose.yml, .opencode/plugins/delivery-workflow-langfuse, .agents/skills/setup-langfuse/SKILL.md

## Revisión

La persona que configura el proyecto revisa esta evaluación antes de cambiar el encargado de la API, añadir un modelo que puntúe ofertas, persistir `hiring_contact` o añadir cualquier otro tratamiento de datos personales.

Fuente: entrevista (2026-12-01), revisión de la PR #13 (2026-12-02); issue #20 (2026-12-03)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
