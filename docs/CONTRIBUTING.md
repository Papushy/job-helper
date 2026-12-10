# Cómo contribuir a job-helper

Esta guía explica cómo proponer un cambio, desde la issue hasta la pull request. Quien revisa solo lee la issue y la pull request; todo lo necesario debe quedar escrito ahí.

## Contexto

job-helper ayuda en la búsqueda de empleo personal: shortlist de ofertas, documentos de candidatura y herramientas locales opcionales (memoria, Telegram).

Antes de tocar nada, lee:

1. [AGENTS.md](../AGENTS.md): reglas para agentes; mandan sobre este documento si hay conflicto.
2. [docs/CONSTITUTION.md](CONSTITUTION.md): objetivo, alcance, principios y datos personales.
3. [README.md](../README.md): arranque y mapa de documentación; [USAGE.md](USAGE.md) y [COMMANDS.md](COMMANDS.md) para el día a día.

## Reglas que no se rompen

Haz:

- Trabaja siempre a partir de una issue.
- Abre la pull request contra la rama que use el equipo (habitualmente `staging` o `main` según el fork).
- Escribe los commits en inglés con [Conventional Commits](https://www.conventionalcommits.org/es/v1.0.0/).
- Pon en la issue las preguntas que necesiten respuesta humana.

No hagas:

- No subas `.env`, credenciales ni datos personales de terceros.
- No des por bueno un cambio que no hayas probado con las comprobaciones de abajo.
- No cites números de issue ni pull request en comentarios de código ni en documentación de producto sin acuerdo del equipo.

## Qué cambios se aceptan

- Correcciones de errores.
- Mejoras del flujo de shortlist, scraping o generación de documentos.
- Documentación: erratas o explicaciones desfasadas.
- Pruebas nuevas o mejores.

Cualquier cambio de arquitectura o de tratamiento de datos personales necesita issue aprobada antes.

## Flujo de trabajo

1. Localiza o crea la issue y entiende la tarea.
2. Lee la constitución y la arquitectura si el cambio cruza capas.
3. Crea la rama `número-tipo-descripción`.
4. Desarrolla y prueba.
5. Abre pull request con `Closes #N` en el cuerpo.
6. Atiende la revisión en la misma rama.

## Comprobaciones antes de pedir revisión

Desde la raíz del repositorio:

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Si una comprobación falla, arréglala antes de seguir. Si no puedes ejecutarla, dilo en la pull request.

## Licencia

job-helper se distribuye bajo [GNU GPL v3](../LICENSE). Al contribuir, la aportación se publica bajo la misma licencia.

Si reutilizas el proyecto, conserva el aviso de [NOTICE](../NOTICE) y menciona el proyecto original indicado en el README.