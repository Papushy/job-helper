# job-helper

Ayuda personal de búsqueda de empleo que recolecta y filtra ofertas de LinkedIn para una persona; objetivo previsto, lista diaria top 5 con scoring local.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): qué es, requisitos, comandos y uso local.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, módulos, fronteras, errores y verificación.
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
