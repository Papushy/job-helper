<!-- setup-compliance sha256=04fa6c289e93fb9561df5f3065664f49835f4614dfc63653eeda2d3b64726172 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-01 · Revisión: 2026-12-02.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** solo la persona que configura y usa el proyecto; no se tratan datos de menores de 14 años; las ofertas públicas no se tratan como datos personales de terceros salvo indicación contraria.
- **Categorías especiales:** no.
- **Estado de la DPIA:** hecha (2026-12-02).

Fuente: docs/CONSTITUTION.md, sección «Datos personales»

## 1. Descripción del tratamiento y sus fines

La finalidad confirmada es recoger y filtrar ofertas de LinkedIn para una persona, en su propio Mac. El perfil se guarda en un fichero local ignorado por git. No se toman decisiones sobre personas. Plazos de conservación decididos: `profile.md` y `criteria.yaml` se conservan en la máquina de la persona hasta que los edita o borra a mano, sin borrado automático; las ofertas leídas no se persisten (la deduplicación usa un conjunto de IDs en memoria por ejecución); el log de ejecuciones (`data/runs.jsonl`) y el fichero de bloqueo (`data/run-block`) se conservan en `data/`, ignorado por git, hasta que la persona los borra a mano, sin borrado automático; las trazas de Langfuse se conservan 30 días.

Fuente: entrevista (2026-12-01), README.md, .env.example, .gitignore, src/job_helper/domain/deduplication.py, src/job_helper/application/run_brake.py, src/job_helper/infrastructure/storage/run_block.py, src/job_helper/infrastructure/storage/run_log.py, .langfuse/docker-compose.yml

## 2. Necesidad y proporcionalidad

Base jurídica decidida: interés legítimo (RGPD 6.1.f), la búsqueda de empleo de la propia persona que configura y ejecuta el tratamiento; responsable e interesado coinciden y no hay derechos de terceros en juego. Los datos se guardan en local y los ficheros reales están fuera de git; los puertos de depuración y de Langfuse escuchan solo en 127.0.0.1.

Fuente: docs/CONSTITUTION.md, .gitignore, README.md, .env.example, entrevista (2026-12-01)

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger más campos de los necesarios del perfil | baja | media | DP-01, RGPD 5 |
| Exponer la cookie de sesión o secretos en registros | baja | alta | DP-11, RGPD 32 |
| Conservar el perfil y los criterios locales sin borrado automático | media | media | DP-01, RGPD 5 |
| Añadir puntuación o ranking sin revisar impacto | media | media | DP-14, RGPD 35 |

Fuente: entrevista (2026-12-01), README.md, .gitignore, docs/CONSTITUTION.md

El único interesado es la persona que configura y usa el proyecto, así que probabilidad y gravedad son una valoración orientativa sobre su propia situación.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Campos de más | Solo los campos que pide la rúbrica; plantillas ficticias versionadas; el log de ejecuciones recoge solo las claves de su contrato y la URL sin consulta ni fragmento | revisar |
| Cookie o secretos en registros | .env, .job-helper/ y data/ ignorados; errores sin valores de cookie; el log de ejecuciones solo recoge señal, fechas, límites, URLs saneadas y el resultado final; el fichero de bloqueo solo recoge señal y fecha | implementado en chrome_session.py, run_brake.py, run_block.py y run_log.py |
| Conservación sin borrado automático | Plazos documentados en la sección 1; la persona borra los ficheros locales a mano cuando deja de buscar | documentado |
| Puntuación sin revisar | Repetir la DPIA al añadir modelo local | pendiente hasta la issue de Ollama |

Fuente: chrome_session.py, run_brake.py, run_block.py, run_log.py, .gitignore, entrevista (2026-12-01), revisión de la PR #13 (2026-12-02)

La persona responsable, única interesada y usuaria, da por revisadas estas medidas al cerrar los huecos de este documento en la PR #13 (2026-12-02).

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
