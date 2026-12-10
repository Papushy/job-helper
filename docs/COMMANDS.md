# Comandos

Los comandos se lanzan desde la raíz del repositorio. La puesta en marcha está en el [README](../README.md); el flujo del notebook y los errores en [USAGE.md](USAGE.md).

## Entorno

```powershell
uv sync
```

Crea `.venv` con Python 3.13 (`.python-version`) e instala el paquete `job_helper`. `uv.lock` fija las versiones.

## Servicios locales (opcionales)

Memoria semántica con Qdrant:

```powershell
docker compose -f .mem0/docker-compose.yml up -d
ollama pull nomic-embed-text
```

Redacción asistida: además necesitas Ollama chat con el modelo de `OLLAMA_CHAT_MODEL` (por ejemplo `ollama pull <modelo>`).

## Chrome

```powershell
uv run python -m job_helper.infrastructure.browser.open_chrome
```

Opcional `--port N` (por defecto 9222). Abre Google Chrome con perfil dedicado `.job-helper/chrome-profile` y depuración remota en `127.0.0.1`. La sesión de LinkedIn se inicia a mano en esa ventana.

## Ejecutar

El notebook, Chrome y los CLIs los lanza la persona: usan tu sesión de LinkedIn y los datos de `data/`.

| Comando | Qué hace |
| --- | --- |
| `uv run jupyter lab` | JupyterLab en la raíz del proyecto. |
| `uv run --env-file .env jupyter lab` | Igual, cargando `.env` (memoria, Telegram, chat). |
| `notebooks/daily_shortlist.ipynb` | Shortlist diaria (pasos en [USAGE.md](USAGE.md#notebook-de-la-shortlist-diaria)). |
| `uv run --env-file .env python -m job_helper.bootstrap.generate_application_documents --offer 1` | Borradores de CV y carta para ofertas de `data/last-shortlist.json`. |
| `uv run python -m job_helper.bootstrap.list_daily_shortlist` | Punto de entrada de script para la shortlist (misma lógica que el notebook, vía bootstrap). |

`generate_application_documents` acepta `--offer` repetible o listas separadas por comas (posiciones `1`–`5` o `linkedin_id`; si el id es un solo dígito, usa `id:3`). `--cv`, `--data-dir`, `--yes` omiten confirmación al sobrescribir artefactos.

Ejemplo de generación con dos ofertas:

```powershell
uv run --env-file .env python -m job_helper.bootstrap.generate_application_documents --offer 1 --offer 43210
```

## Calidad

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Los cuatro tienen que terminar en verde antes de dar un cambio por bueno. `lint-imports` comprueba las fronteras de [ARCHITECTURE.md](ARCHITECTURE.md).

Para corregir formato y algunos avisos de Ruff:

```powershell
uv run ruff format .
uv run ruff check --fix .
```