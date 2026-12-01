<!-- setup-compliance sha256=04fa6c289e93fb9561df5f3065664f49835f4614dfc63653eeda2d3b64726172 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-01.

## Datos del proyecto

- **Rol en el tratamiento:** no declarado.
- **Interesados:** no declarados.
- **Categorías especiales:** no declaradas.
- **Estado de la DPIA:** no declarado.

Fuente: docs/CONSTITUTION.md, sección «Datos personales» (ausente)

> **Hueco:** El proyecto no declara datos personales; no se inventa rol, interesados ni estado de DPIA.

## 1. Descripción del tratamiento y sus fines

La finalidad confirmada es recoger y filtrar ofertas de LinkedIn para una persona, en su propio Mac. El perfil se guarda en un fichero local ignorado por git. No se toman decisiones sobre personas. La retención de trazas locales de Langfuse es de 30 días; el resto de plazos no están fijados.

Fuente: entrevista (2026-12-01), README.md, .env.example

> **Hueco:** No hay plazo de conservación definido para el perfil ni para las ofertas ya vistas.

## 2. Necesidad y proporcionalidad

Base jurídica no declarada. Los datos se guardan en local y los ficheros reales están fuera de git; los puertos de depuración y de Langfuse escuchan solo en 127.0.0.1.

Fuente: .gitignore, README.md, .env.example, entrevista (2026-12-01)

> **Hueco:** Falta declarar la base jurídica (DP-02, RGPD 6).

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger más campos de los necesarios del perfil | baja | media | DP-01, RGPD 5 |
| Exponer la cookie de sesión o secretos en registros | baja | alta | DP-11, RGPD 32 |
| Conservar ofertas o perfil sin plazo definido | media | media | DP-01, RGPD 5 |
| Añadir puntuación o ranking sin revisar impacto | media | media | DP-14, RGPD 35 |

Fuente: entrevista (2026-12-01), README.md, .gitignore

> **Hueco:** No hay interesados declarados, así que probabilidad y gravedad son una valoración orientativa.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Campos de más | Solo los campos que pide la rúbrica; plantillas ficticias versionadas | revisar |
| Cookie o secretos en registros | .env y .job-helper/ ignorados; errores sin valores de cookie | implementado en chrome_session.py |
| Sin plazo de conservación | Fijar plazos para datos vistos y perfil | pendiente |
| Puntuación sin revisar | Repetir la DPIA al añadir modelo local | pendiente |

Fuente: chrome_session.py, .gitignore, entrevista (2026-12-01)

> **Hueco:** La persona responsable debe confirmar las medidas.

## Registro local de trazas

- **Monitoreo local de trazas:** Langfuse v3 activado con setup-langfuse; hooks y plugin de OpenCode registrados.
- **Dónde se guardan:** contenedores locales bajo .langfuse/, enlazados solo a 127.0.0.1.
- **Retención documentada:** 30 días; reset --drop-data borra los datos de inmediato.
- **Ámbito y acceso:** solo la persona en su máquina; las trazas no salen del equipo; sin telemetría anónima del producto.

Fuente: .env, .env.example, .langfuse/docker-compose.yml, .opencode/plugins/delivery-workflow-langfuse

> **Hueco:** No se han definido responsables de revisión de las trazas ni criterios de borrado anticipado.

## Revisión

La persona que configura el proyecto revisa esta evaluación antes de añadir un modelo de IA, puntuación de ofertas o cualquier tratamiento de datos personales.

Fuente: entrevista (2026-12-01)

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
