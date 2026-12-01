# job-helper

job-helper es una ayuda personal para la búsqueda de empleo. El repositorio contiene la base del proyecto: el paquete Python en `src/job_helper/`, con las capas vacías, y los comandos de instalación, tests, linter y fronteras. Las capas y sus fronteras están en `docs/ARCHITECTURE.md`.

El objetivo previsto es una lista diaria con las cinco ofertas de LinkedIn que mejor encajan con el perfil de la persona: conexión de Playwright al Chrome real por CDP, un modelo local de Ollama en Docker a través de LangChain y LangGraph, y un notebook de Jupyter como interfaz. Coste cero. Esas piezas llegan en issues posteriores.

## Perfil y criterios

El repositorio solo guarda las plantillas con datos ficticios: `profile.example.md` y `criteria.example.yaml`, en la raíz. Copia cada plantilla al fichero real y rellénalo en local:

```bash
cp profile.example.md profile.md
cp criteria.example.yaml criteria.yaml
```

`.gitignore` deja fuera `profile.md` y `criteria.yaml`. Los ficheros reales no se suben.

## Requisitos

- uv
- Python 3.13, fijado en `.python-version`. `uv sync` usa un Python 3.13 gestionado por uv.
- Docker, para el modelo de Ollama previsto
- Chrome, para la conexión por CDP prevista

## Comandos

Instalar las dependencias:

```bash
uv sync
```

Tests:

```bash
uv run pytest
```

Linter:

```bash
uv run ruff check
```

Formato:

```bash
uv run ruff format --check
```

Fronteras de importación:

```bash
uv run lint-imports
```
