<!-- setup-compliance sha256=40c08708972023bcb2c79501a64f5a1a29f408a3df8ba1b913aa949229c93431 -->
# Threat model

Fecha: 2026-12-01 · Revisión: 2026-12-02.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Cookie de sesión li_at | Perfil .job-helper/ (ignorado) | Da acceso a la cuenta de LinkedIn |
| Token de GitHub y claves Langfuse | .env (ignorado) | Permite abrir issues/PR y consultar trazas |
| Perfil y criterios reales | profile.md y criteria.yaml (ignorados) | Contienen los datos de búsqueda de la persona |
| Servicios locales | Ollama y Langfuse en 127.0.0.1 | Procesan trazas y, cuando se integren, prompts |
| Registro local de incidentes y ejecuciones | data/run-block y data/runs.jsonl (ignorados) | El fichero de bloqueo y el log de ejecuciones nombran la señal de riesgo y su fecha para que la persona revise; no contienen cookies ni secretos |

Fuente: README.md, .gitignore, .env.example, chrome_session.py, run_block.py, run_log.py

Decisión: no hay copias de seguridad. Los ficheros reales (.env, .job-helper/, data/, output/, profile.md, criteria.yaml y .langfuse/) solo existen en el Mac de la persona y están ignorados por git; su pérdida es aceptable porque el repositorio conserva las plantillas (`profile.example.md`, `criteria.example.yaml`) para recrear la configuración.

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Local, dueña del equipo | Usar la herramienta para su búsqueda de empleo |
| Scripts del proyecto | Perfil de Chrome y ficheros locales | Recoger y filtrar ofertas |
| Langfuse y Ollama locales | Solo 127.0.0.1 | Registrar trazas y ejecutar modelos |
| LinkedIn | Servicio externo de origen de ofertas | Fuente pública de ofertas |

Fuente: entrevista (2026-12-01), README.md, .env.example

No hay otros usuarios ni perfiles de acceso: el sistema es de una sola persona, en local y sin servicio remoto (docs/CONSTITUTION.md, «Alcance»).

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones | Futuros prompts con IA | No implementado aún: Ollama local y prompts del proyecto; revisar al integrar IA |
| T-02 | Fuga de datos por las respuestas | Perfil y criterios | Sin servicio externo de IA; texto recortado y modelo local cuando se integre |
| T-03 | Envenenamiento de datos | Ofertas recogidas | Solo lectura y filtros deterministas; sin entrenamiento propio |
| T-04 | Robo de cookie o sesión | Perfil Chrome | Perfil dedicado ignorado por git; sin automatización de login; puerto solo en 127.0.0.1 |
| T-05 | Secretos en logs o errores | .env y Langfuse | Mensajes sin cookie ni claves; .env y data/ ignorados; el log de ejecuciones tiene claves cerradas y URL sin consulta ni fragmento; `data/run-block` y `data/runs.jsonl` se escriben con modo 0600 y O_NOFOLLOW; telemetría enmascarada |
| T-06 | Puerto local alcanzable desde la red | CDP y Langfuse | Enlace solo a 127.0.0.1 y puerto abierto mientras corre la sesión |
| T-07 | Seguir navegando tras una señal de riesgo (CAPTCHA, actividad inusual o sesión cerrada) | Cookie de sesión y cuenta de LinkedIn | Freno fail-closed: detect_risk clasifica la página, RunBrake para la ejecución y escribe data/run-block, y las ejecuciones nuevas se rechazan hasta el borrado manual del fichero |

Fuente: chrome_session.py, port_lease.py, session_policy.py, risk_signal.py, run_brake.py, run_block.py, run_log.py, .env.example, .langfuse/docker-compose.yml, entrevista (2026-12-01)

T-01 y T-02 no tienen mitigación completa porque todavía no hay IA implementada: se revisan en la issue que integre Ollama con LangChain en `src/job_helper/infrastructure/ai/` (docs/ARCHITECTURE.md).

## Riesgo residual

Queda el riesgo de que la sesión de LinkedIn expire o de que cambien los selectores de la página; la persona debe revisar las primeras ejecuciones. Si LinkedIn cambia sus URL o títulos, los marcadores de riesgo pueden quedar desfasados; el freno es fail-closed y la persona revisa el fichero de bloqueo y el log. Las amenazas de IA sin implementar quedan abiertas hasta la issue de Ollama.

Fuente: entrevista (2026-12-01), README.md

La persona que configura y usa el proyecto, única usuaria e interesada, acepta el riesgo residual.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
