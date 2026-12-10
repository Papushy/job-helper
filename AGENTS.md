# job-helper

Guía para trabajar en este repositorio: documentos, comandos de verificación, flujo de trabajo e idioma.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): qué es el repo, requisitos, arranque y enlaces a la documentación.
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md): perfil, `criteria.yaml`, CV y variables de entorno.
- [docs/USAGE.md](docs/USAGE.md): notebook, shortlist, memoria, Telegram, riesgo y borrado.
- [docs/COMMANDS.md](docs/COMMANDS.md): comandos de entorno, ejecución y calidad.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, módulos, fronteras, errores y verificación.
- [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md): cómo proponer cambios.
- [docs/ai-act.md](docs/ai-act.md): clasificación orientativa del AI Act.
- [docs/dpia.md](docs/dpia.md): evaluación de impacto en protección de datos.
- [docs/security.md](docs/security.md): modelo de amenazas.
- [docs/system-card.md](docs/system-card.md): ficha del sistema.

## Comandos

- `uv sync`
- `uv run pytest`
- `uv run ruff check`
- `uv run ruff format --check`
- `uv run lint-imports`

## Cómo se trabaja

Simple mode. Rama base `staging`. Una tarea cada vez en `staging`. PR `staging` → `main` sin draft; la persona fusiona con merge commit. Commits en inglés, conventional commits. Spec, issue, PR y documentación en español. Verificación completa antes de entregar: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run lint-imports`.

## Idioma

Documentación en español. Commits en inglés. Respuestas en español. Prosa declarativa y concreta.
