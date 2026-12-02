<!-- setup-compliance sha256=5cc06304df494500e78372edeb78cf29b34bf02d9138fd77041103a76bcdb467 -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-01 · Revisión: 2026-12-02.

## Sistema evaluado

- **Descripción:** Herramienta local que recoge y filtra ofertas de LinkedIn para una persona. Hoy no hay dependencias de IA en el manifiesto: la puntuación con modelo local está prevista en el plan, no implementada.
- **Rol de la persona responsable:** responsable del despliegue, la persona que configura y ejecuta el proyecto en su Mac. Proveedor: ninguno; el sistema no se comercializa ni se pone en servicio para terceros. docs/CONSTITUTION.md declara el rol en el tratamiento de datos (responsable).

Fuente: pyproject.toml, README.md, docs/CONSTITUTION.md y entrevista (2026-12-01)

## Categoría propuesta

- **Categoría:** riesgo mínimo.
- **Motivo:** La finalidad confirmada es solo recoger y filtrar ofertas; no hay prácticas prohibidas, producto del anexo I, uso del anexo III ni obligaciones de transparencia del art. 50 en el sistema actual.
- **Artículos y anexos:** art. 5, art. 6.1 y 6.2, anexos I y III, art. 50; ausencia de coincidencia según el paso 6 de la guía.

Fuente: entrevista (2026-12-01)

## Recorrido de la clasificación

| Paso | Pregunta | Respuesta | Artículo |
| --- | --- | --- | --- |
| 1 | Prácticas prohibidas | No: no hay manipulación, biometría, emociones ni puntuación ciudadana. | art. 5 |
| 2 | Producto del anexo I | No: no es componente de seguridad de un producto armonizado. | art. 6.1, anexo I |
| 3 | Ámbito del anexo III | No: la finalidad confirmada es recoger y filtrar ofertas, no seleccionar ni evaluar personas. | art. 6.2, anexo III |
| 4 | Excepciones | No aplica: el paso 3 no dio alto riesgo. | art. 6.3 y 6.4 |
| 5 | Transparencia | No aplica: no interactúa con personas ni genera contenido sintético. | art. 50 |

Fuente: entrevista (2026-12-01), guía de clasificación de la skill

Si se añade puntuación de ofertas con modelo local, hay que repetir los pasos 3 y 5: la finalidad del sistema cambia.

## Obligaciones asociadas

Sin obligaciones específicas del Reglamento más allá de la alfabetización en IA y los códigos de conducta voluntarios. No se afirma que estén resueltas.

Fuente: Reglamento (UE) 2024/1689, art. 4 y art. 55

## Siguiente revisión

Al integrar un modelo de IA (Ollama/LangChain) o cualquier puntuación, recomendación o decisión sobre ofertas o personas.

Fuente: entrevista (2026-12-01), README.md

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
