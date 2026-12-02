<!-- setup-compliance sha256=04fa6c289e93fb9561df5f3065664f49835f4614dfc63653eeda2d3b64726172 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-01 · Revisión: 2026-12-02.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona que configura y usa el proyecto y, desde la issue #18, las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que los mencionan se tratan como datos personales de terceros (respuesta CL-01, 2026-12-02). No se tratan datos de menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** hecha (2026-12-02), revalidada (2026-12-02) por la issue #18 al entrar los reclutadores como terceros.

Fuente: docs/CONSTITUTION.md, sección «Datos personales»; issue #18 (CL-01, 2026-12-02)

## 1. Descripción del tratamiento y sus fines

La finalidad confirmada es recoger y filtrar ofertas de LinkedIn para una persona, en su propio Mac. El perfil se guarda en un fichero local ignorado por git. No se toman decisiones sobre personas. Desde la issue #18 el tratamiento incluye el detalle de oferta: `extract_offer_detail` saca el texto visible de la descripción y de la sección «Conoce al equipo de contratación», que trae nombres y cargos de reclutadores —datos personales de terceros, de fuente pública y con carácter profesional—. Plazos de conservación decididos: `profile.md` y `criteria.yaml` se conservan en la máquina de la persona hasta que los edita o borra a mano, sin borrado automático; el contenido de las ofertas leídas no se persiste (la deduplicación usa un conjunto de IDs en memoria por ejecución) y el texto del detalle, incluida la persona de contacto, vive solo en memoria durante la ejecución —no se escribe en disco, no entra en el log de ejecuciones ni en los errores; las URLs de las ofertas abiertas quedan solo como visitas saneadas registradas por el freno en `data/runs.jsonl`—; si una versión futura persiste `hiring_contact`, la conservación y el aviso del art. 14.5.b se reevalúan antes de ese cambio; el log de ejecuciones (`data/runs.jsonl`) y el fichero de bloqueo (`data/run-block`) se conservan en `data/`, ignorado por git, hasta que la persona los borra a mano, sin borrado automático; las trazas de Langfuse se conservan 30 días.

Fuente: entrevista (2026-12-01), README.md, .env.example, .gitignore, src/job_helper/domain/deduplication.py, src/job_helper/application/run_brake.py, src/job_helper/infrastructure/storage/run_block.py, src/job_helper/infrastructure/storage/run_log.py, .langfuse/docker-compose.yml; issue #18: src/job_helper/domain/offer_detail.py, src/job_helper/infrastructure/browser/linkedin_jobs.py (2026-12-02)

## 2. Necesidad y proporcionalidad

Base jurídica decidida: interés legítimo (RGPD 6.1.f). La exención de actividad estrictamente personal (RGPD 2.2.c) no ampara el tratamiento: el criterio del TJUE en C-212/13 y C-101/01 no la extiende a la búsqueda de empleo cuando hay datos de terceros. La premisa original «responsable e interesado coinciden y no hay derechos de terceros en juego» queda corregida por la issue #18: los nombres del equipo de contratación son datos de terceros. El test de tres partes del considerando 47 se documenta aquí:

- **Interés:** real y lícito — la búsqueda de empleo de la propia persona, finalidad personal declarada en docs/CONSTITUTION.md.
- **Necesidad:** saber quién contrata antes de decidir si se visita un perfil aporta a esa búsqueda y no hay medio menos invasivo dentro de la herramienta para obtener el mismo dato de la oferta.
- **Equilibrio:** el impacto sobre los reclutadores es mínimo: dato profesional de una oferta pública, tratamiento local en la máquina de la persona, sin difusión, sin comunicación a terceros, sin perfilado ni decisiones sobre esas personas, solo en memoria y sin persistencia. La información al interesado se presta por el cauce del RGPD 14.5.b: informar individualmente a cada reclutador es un esfuerzo desproporcionado; el aviso publicado en README.md, sección «Aviso a equipos de contratación», sustituye la notificación individual y mantiene el equilibrio. La exención decae si `hiring_contact` llega a persistirse.

Los datos se guardan en local y los ficheros reales están fuera de git; los puertos de depuración y de Langfuse escuchan solo en 127.0.0.1.

Fuente: docs/CONSTITUTION.md, .gitignore, README.md, .env.example, entrevista (2026-12-01); issue #18: CL-01 (legal-advisor, 2026-12-02; EUR-Lex CELEX 32016R0679, 62013CJ0212, 62016CJ0434, 62001CJ0101)

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger más campos de los necesarios del perfil | baja | media | DP-01, RGPD 5 |
| Exponer la cookie de sesión o secretos en registros | baja | alta | DP-11, RGPD 32 |
| Conservar el perfil y los criterios locales sin borrado automático | media | media | DP-01, RGPD 5 |
| Añadir puntuación o ranking sin revisar impacto | media | media | DP-14, RGPD 35 |
| Recoger nombres de terceros del equipo de contratación sin informarles individualmente | media | baja | DP-06, DP-01, RGPD 14, RGPD 5 |

Fuente: entrevista (2026-12-01), README.md, .gitignore, docs/CONSTITUTION.md; issue #18 (2026-12-02)

Los interesados son la persona que configura y usa el proyecto y, desde la issue #18, los reclutadores mencionados en las ofertas. Probabilidad y gravedad son una valoración orientativa: para la persona, sobre su propia situación; para los reclutadores, un impacto bajo porque el dato es profesional, público en su fuente, tratado en local, sin difusión, sin perfilado y solo en memoria.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Campos de más | Solo los campos que pide la rúbrica; plantillas ficticias versionadas; el log de ejecuciones recoge solo las claves de su contrato y la URL sin consulta ni fragmento | revisar |
| Cookie o secretos en registros | .env, .job-helper/ y data/ ignorados; errores sin valores de cookie; el log de ejecuciones solo recoge señal, fechas, límites, URLs saneadas y el resultado final; el fichero de bloqueo solo recoge señal y fecha | implementado en chrome_session.py, run_brake.py, run_block.py y run_log.py |
| Conservación sin borrado automático | Plazos documentados en la sección 1; la persona borra los ficheros locales a mano cuando deja de buscar | documentado |
| Puntuación sin revisar | Repetir la DPIA al añadir modelo local | pendiente hasta la issue de Ollama |
| Datos de terceros del equipo de contratación | Del detalle solo se extraen descripción y contacto (`extract_offer_detail`), sin imágenes ni otras secciones; `hiring_contact` vive solo en memoria, sin persistencia, y no entra en errores ni en el log; fixtures de tests con datos ficticios; aviso publicado en README.md (RGPD 14.5.b) | implementado en offer_detail.py y linkedin_jobs.py; documentado en README.md y sección 2 |

Fuente: chrome_session.py, run_brake.py, run_block.py, run_log.py, .gitignore, entrevista (2026-12-01), revisión de la PR #13 (2026-12-02); issue #18: offer_detail.py, linkedin_jobs.py, README.md (2026-12-02)

La persona responsable, que al cerrar los huecos de este documento en la PR #13 (2026-12-02) era la única interesada, da por revisadas estas medidas. La issue #18 revalidó la evaluación el 2026-12-02 al entrar los reclutadores como terceros: se añadieron la categoría de interesados, el test de tres partes de la sección 2, el riesgo y la medida de las secciones 3 y 4, y el aviso del art. 14.5.b publicado en README.md.

## Registro local de trazas

- **Monitoreo local de trazas:** Langfuse v4.90.0 activado con setup-langfuse; hooks y plugin de OpenCode registrados.
- **Dónde se guardan:** contenedores locales bajo .langfuse/ (Langfuse, Langfuse worker, ClickHouse 25.12, Postgres 17.12, Redis 7.4.12 y MinIO), enlazados solo a 127.0.0.1.
- **Retención documentada:** 30 días; `reset --drop-data` borra los datos locales de inmediato, tras confirmación de la persona; no quedan datos tras el reset.
- **Ámbito y acceso:** solo la persona en su máquina; las trazas no salen del equipo; sin telemetría anónima del producto.
- **Revisión y borrado anticipado:** la persona que configura el proyecto revisa las trazas; el borrado anticipado se hace con `setup-langfuse reset --drop-data`.

Fuente: .env, .env.example, .langfuse/docker-compose.yml, .opencode/plugins/delivery-workflow-langfuse, .agents/skills/setup-langfuse/SKILL.md

## Revisión

La persona que configura el proyecto revisa esta evaluación antes de añadir un modelo de IA, puntuación de ofertas o cualquier tratamiento de datos personales.

Fuente: entrevista (2026-12-01), revisión de la PR #13 (2026-12-02)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
