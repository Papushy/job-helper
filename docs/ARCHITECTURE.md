# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos.

job-helper es un paquete Python (`src/job_helper/`) gestionado con uv. La interfaz prevista es un notebook de Jupyter. Las piezas marcadas como «prevista» llegan en issues posteriores; su ruta ya está fijada aquí.

## Mapa de capas

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/` | Prevista: `notebooks/daily.ipynb`. Llama a los casos de uso a través de `job_helper.composition`; no importa dominio ni infraestructura. |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos. Puertos previstos: `OfferSource`, `OfferScorer` y `ProfileSummarizer`. |
| Dominio | `src/job_helper/domain/` | Conceptos y reglas previstos: `JobOffer`, filtros, deduplicación, `VolumeBudget` y `HumanPacer`. |
| Infraestructura | `src/job_helper/infrastructure/` | `browser/`: Chrome por CDP con Playwright y LinkedIn. `ai/`: LangChain y LangGraph con Ollama. `storage/`: ficheros locales. |
| Shared | Sin carpeta | Se crea `src/job_helper/shared/` con la primera pieza genérica sin negocio. |
| Platform | Sin carpeta | Se crea `src/job_helper/platform/` si hace falta. |
| Raíz de composición | `src/job_helper/composition.py` | Único sitio donde se crean las dependencias concretas. |
| Pruebas | `tests/` | Suite actual: `tests/test_package.py` y `tests/test_local_templates.py`. Árbol paralelo previsto: `tests/domain/`, `tests/application/`, `tests/infrastructure/`. |
| Plantillas locales | `profile.example.md`, `criteria.example.yaml` | Raíz del repositorio, fuera de las capas. Texto de ejemplo con datos ficticios. `profile.md` y `criteria.yaml` no se versionan. |

## Módulos

- Cómo se reconoce un módulo: el proyecto tiene un solo módulo, `job_helper`.
- API pública: los casos de uso de `job_helper.application` y las funciones de `job_helper.composition` que los entregan montados.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Celdas delgadas: validan la entrada, invocan un caso de uso y muestran el resultado. |
| `src/job_helper/infrastructure/ai/` | Infraestructura | LangChain y LangGraph solo se importan aquí. |
| `src/job_helper/infrastructure/browser/` | Infraestructura | Playwright solo se importa aquí. |

## Intensidad y organización

- Intensidad:
  - `job_helper`: completa. Las reglas de negocio del dominio están previstas: deduplicación, presupuesto de volumen y ritmo humano. `src/job_helper/domain/` declara la capa en su docstring.
- Organización: solo por capa, dentro de `src/job_helper/`.
- Nombres de archivo: `snake_case.py`, según PEP 8.
- Unidades por archivo: un caso de uso por archivo; los puertos de la aplicación, un archivo por puerto.

## Estilo de los casos de uso

Funciones fábrica, el mismo estilo en todos los módulos (R-PAR-08). Cada caso de uso es una función que recibe los puertos y devuelve la función que ejecuta el caso de uso con su comando.

```python
def build_daily_shortlist(offers: OfferSource, scorer: OfferScorer):
    def execute(command: BuildDailyShortlistCommand) -> Shortlist: ...

    return execute
```

## Errores de dominio

- Cómo se entregan (excepciones o valores de error): excepciones, la forma natural de Python.
- Dónde vive el catálogo: `src/job_helper/domain/errors.py`, previsto.
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio (protocolo, logs, trazabilidad): el notebook muestra el mensaje del error de dominio; un error técnico se muestra sin detalles internos ni secretos.

Una sola forma en todos los módulos (R-ERR-05). Si no hay nada decidido, la natural del lenguaje.

## Verificación de fronteras

- Herramienta: import-linter, dependencia de desarrollo, configurada en `[tool.importlinter]` de `pyproject.toml`.
- Comando: `uv run lint-imports`.
- Tabla: `root_package = "job_helper"` e `include_external_packages = true`. Sin `[tool.importlinter]` el comando termina con código 1 y escribe «Could not read any configuration».

`[[tool.importlinter.contracts]]` declara cuatro contratos:

1. **Capas de job_helper** (`layers`). De más alta a más baja: `job_helper.infrastructure`, `job_helper.application`, `job_helper.domain`. Una capa superior puede importar de una inferior. Una inferior no importa de una superior.
2. **Independencia de adaptadores de infraestructura** (`independence`). `job_helper.infrastructure.browser`, `job_helper.infrastructure.ai` y `job_helper.infrastructure.storage` no se importan entre sí.
3. **Sin LangChain ni LangGraph fuera de ai** (`forbidden`). `job_helper.domain`, `job_helper.application`, `job_helper.infrastructure.browser`, `job_helper.infrastructure.storage` y `job_helper.composition` no importan `langchain` ni `langgraph`.
4. **Sin Playwright fuera de browser** (`forbidden`). `job_helper.domain`, `job_helper.application`, `job_helper.infrastructure.ai`, `job_helper.infrastructure.storage` y `job_helper.composition` no importan `playwright`.

El notebook no es un paquete Python: import-linter no lo analiza y sus imports se revisan a mano con la checklist (R-AGT-06).

Linter y formateador: Ruff (`uv run ruff check` y `uv run ruff format --check`). `ruff format` recorre `*.py`, `*.pyi`, `*.ipynb` y `*.md` (respeta `.gitignore`) y formatea los bloques Python del Markdown, incluido el ejemplo de este fichero.

**R-EST-06 (DEF)** El proyecto DEBERÍA verificar en integración continua las reglas R-GEN-04, R-DOM-01, R-PRE-04, R-SHR-01 y R-EST-02 con una herramienta automática de análisis de dependencias del ecosistema del proyecto, configurada con contratos de capas y de importaciones prohibidas sobre las rutas del mapa.

## Excepciones y decisiones

Cualquier salto de un INV o desviación de un DEBERÍA se registra aquí.

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-11-30 | R-AGT-07 | LangChain y LangGraph solo se importan en `src/job_helper/infrastructure/ai/`. | El dominio y la aplicación no dependen del proveedor de IA; el contrato «Sin LangChain ni LangGraph fuera de ai» lo comprueba. |
| 2026-11-30 | R-EST-06 | Sin integración continua: las fronteras se comprueban en local con `uv run lint-imports`. | El proyecto no tiene CI. |
