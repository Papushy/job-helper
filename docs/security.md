<!-- setup-compliance sha256=40c08708972023bcb2c79501a64f5a1a29f408a3df8ba1b913aa949229c93431 -->
# Threat model

Fecha: 2026-12-01 · Revisión: 2026-12-03.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Cookie de sesión li_at | Perfil .job-helper/ (ignorado) | Da acceso a la cuenta de LinkedIn |
| Token de GitHub y claves Langfuse | .env (ignorado) | Permite abrir issues/PR y consultar trazas |
| Perfil y criterios reales | profile.md y criteria.yaml (ignorados) | Contienen los datos de búsqueda de la persona |
| Clave de la API de OpenCode | .env (ignorado) | Permite usar la API de OpenCode, con coste por uso |
| Servicios locales | Langfuse y Qdrant de la memoria en 127.0.0.1 | Procesan trazas y los vectores de la memoria |
| Perfil, descripciones de ofertas y memoria | data/mem0-qdrant, data/mem0_history.db, data/mem0 y data/offer-state.sqlite (ignorados) | Copias del texto original del perfil y de las ofertas evaluadas, que se conservan 30 días; `offer-state.sqlite` guarda solo el ID, el estado y la fecha de marcado, sin descripciones |
| Registro local de incidentes y ejecuciones | data/run-block y data/runs.jsonl (ignorados) | El fichero de bloqueo y el log de ejecuciones nombran la señal de riesgo y su fecha para que la persona revise; no contienen cookies ni secretos |

Fuente: README.md, .gitignore, .env.example, chrome_session.py, run_block.py, run_log.py

Decisión: no hay copias de seguridad. Los ficheros reales (.env, .job-helper/, data/, output/, profile.md, criteria.yaml y .langfuse/) solo existen en el Mac de la persona y están ignorados por git; su pérdida es aceptable porque el repositorio conserva las plantillas (`profile.example.md`, `criteria.example.yaml`) para recrear la configuración.

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Local, dueña del equipo | Usar la herramienta para su búsqueda de empleo |
| Scripts del proyecto | Perfil de Chrome y ficheros locales | Recoger y filtrar ofertas |
| Langfuse y Qdrant de la memoria, locales | Solo 127.0.0.1 | Registrar trazas y guardar los vectores de la memoria |
| API de OpenCode | Servicio externo; recibe el texto del perfil y, por oferta, su título y su descripción | Embeddings de la memoria; es encargada del tratamiento (DP-10) |
| LinkedIn | Servicio externo de origen de ofertas | Fuente pública de ofertas |

Fuente: entrevista (2026-12-01), README.md, .env.example

No hay otros usuarios ni perfiles de acceso: el sistema es de una sola persona, en local y sin servicio remoto (docs/CONSTITUTION.md, «Alcance»).

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones por el texto de las ofertas | Chat de la memoria y descripciones de ofertas | El texto de la oferta no entra en el chat al guardar (`infer=False`); la puntuación no usa el chat, el código no lee la respuesta del modelo y ninguna acción depende de ella |
| T-02 | Fuga de datos a la API de OpenCode | Perfil, criterios y ofertas evaluadas | La API de OpenCode es encargada (DP-10, RGPD 28); solo recibe el texto del perfil, el título y la descripción de cada oferta, nunca `hiring_contact`; el ID, la empresa, la URL y el total son metadatos locales; telemetría de Mem0 desactivada; el contrato de encargo se verifica antes de usar datos reales (CL-02) |
| T-03 | Envenenamiento de datos | Ofertas recogidas | Recolección de solo lectura (`LinkedInJobSearch` no escribe en la página, no hace clic ni inicia sesión) y filtros deterministas; la extracción de tarjetas es una función pura del dominio; sin entrenamiento propio |
| T-04 | Robo de cookie o sesión | Perfil Chrome | Perfil dedicado ignorado por git; sin automatización de login; puerto solo en 127.0.0.1 |
| T-05 | Secretos en logs o errores | .env, Langfuse y clave de la API de OpenCode | Mensajes sin cookie ni claves; la clave de la API va con `repr=False` y los errores de la memoria no incluyen clave, perfil ni descripción; .env y data/ ignorados; el log de ejecuciones tiene claves cerradas y URL sin consulta ni fragmento; `data/run-block` y `data/runs.jsonl` se escriben con modo 0600 y O_NOFOLLOW; telemetría enmascarada |
| T-06 | Puerto local alcanzable desde la red | CDP, Langfuse y Qdrant de la memoria | Enlace solo a 127.0.0.1 (CDP, Langfuse y `127.0.0.1:6334`) y puerto abierto mientras corre la sesión |
| T-07 | Seguir navegando tras una señal de riesgo (CAPTCHA, actividad inusual o sesión cerrada) | Cookie de sesión y cuenta de LinkedIn | Freno fail-closed: detect_risk clasifica la página, la recolección llama RunBrake.observe en cada página antes de desplazar y extraer, RunBrake para la ejecución y escribe data/run-block, y las ejecuciones nuevas se rechazan hasta el borrado manual del fichero |
| T-08 | Copias de descripciones de ofertas más allá de 30 días | Qdrant y historial de Mem0 | Plazo de 30 días documentado; borrado manual con los pasos del README (RF-17, RF-18, RF-24); sin borrado automático en esta versión |
| T-09 | Envío de textos a un destinatario no declarado por la telemetría de Mem0 | Perfil y ofertas evaluadas | `MEM0_TELEMETRY` vale `False` antes de crear el cliente, sin depender del entorno de la persona (RF-25) |

Fuente: chrome_session.py, port_lease.py, session_policy.py, risk_signal.py, run_brake.py, run_block.py, run_log.py, search_url.py, job_card.py, offer_detail.py, linkedin_jobs.py, .env.example, .langfuse/docker-compose.yml, entrevista (2026-12-01); issue #18 (2026-12-02); issue #20: semantic_memory.py, offer_state.py, build_daily_shortlist.py, .mem0/docker-compose.yml (2026-12-03); offer_state_store.py (2026-12-03)

T-02 sigue abierta hasta verificar el contrato de encargo con la API de OpenCode (CL-02, pendiente antes de usar datos reales). T-01 se revisa al cambiar el uso del chat: si la puntuación pasa a usar el modelo, o el código empieza a leer su respuesta, el riesgo cambia y hay que reevaluarlo.

Los tests del freno y de la recolección usan HTML guardado como fixture y dobles de página, sin red ni LinkedIn real, y no inyectan señales reales. La recolección no persiste el contenido de las ofertas: lee las tarjetas de búsqueda, abre el detalle de las aptas con `open_offer` y devuelve una tupla en memoria; el equipo de contratación no se escribe en disco ni entra en el log. La única huella en disco de una apertura es la URL saneada que el freno registra como visita en `data/runs.jsonl`, igual que con las páginas de búsqueda. La shortlist sí guarda la descripción de las ofertas evaluadas en Qdrant y en el historial de Mem0 durante 30 días (T-08); el `hiring_contact` no entra en esos almacenes.

## Riesgo residual

Queda el riesgo de que la sesión de LinkedIn expire o de que cambie el DOM de las páginas de búsqueda y de detalle: la extracción no depende de clases CSS de LinkedIn (reconoce el enlace `/jobs/view/<id>` y el texto visible; el detalle, los encabezados «Descripción» y «Conoce al equipo de contratación»), pero un cambio de DOM puede dejar la recolección sin tarjetas o el detalle sin textos; una página sin resultados no es un error y la persona debe revisar las primeras ejecuciones. Si LinkedIn cambia sus URL o títulos, los marcadores de riesgo pueden quedar desfasados; el freno es fail-closed y la persona revisa el fichero de bloqueo y el log. Las amenazas de la memoria y de la API de OpenCode (T-01, T-02) quedan abiertas hasta verificar el encargo (CL-02).

Fuente: entrevista (2026-12-01), README.md

La persona que configura y usa el proyecto acepta el riesgo residual. Es la usuaria y la interesada del tratamiento principal; los reclutadores mencionados en las ofertas son terceros interesados desde la issue #18, con un impacto mínimo según el criterio de `docs/dpia.md` (secciones 2 a 4).

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
