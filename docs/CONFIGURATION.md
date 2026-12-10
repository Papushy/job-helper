# Configuración

Referencia de los ficheros que editas en local: `profile.md`, `criteria.yaml`, `cv.md` y variables de entorno. La puesta en marcha está en el [README](../README.md); el uso diario en [USAGE.md](USAGE.md).

## Perfil, criterios y CV

```powershell
Copy-Item profile.example.md profile.md
Copy-Item criteria.example.yaml criteria.yaml
Copy-Item cv.example.md cv.md
```

En macOS y Linux usa `cp` en lugar de `Copy-Item`. Los tres ficheros reales no van a git; el repositorio solo versiona las plantillas con datos ficticios.

`load_criteria`, en `job_helper.infrastructure.storage.criteria`, lee `criteria.yaml` y devuelve `Criteria`. La ruta por defecto es `criteria.yaml` en el directorio de trabajo. `preferences.desired_seniority` es obligatorio: `junior`, `mid` o `senior`. Un `criteria.yaml` sin ese campo no carga, y el error de `CriteriaLoadError` nombra el campo. `accepted_languages` es una clave de primer nivel. Quien ya tiene un `criteria.yaml` local añade `accepted_languages` y `preferences.desired_seniority` para que el cargador lo acepte.

`FileProfileSource`, en `job_helper.infrastructure.storage.profile`, lee `profile.md` en UTF-8. Un fichero ausente, ilegible o vacío lanza `ProfileLoadError`, con la ruta y la causa.

El CV canónico en `cv.md` alimenta la redacción asistida (`generate_application_documents`); el perfil en `profile.md` sirve para puntuar ofertas. Son ficheros distintos.

La plantilla `criteria.example.yaml` documenta búsquedas, límites (`max_searches`, `max_offers_opened`, `fit_threshold`, …), preferencias, exclusiones y la rúbrica de puntuación. Los comentarios del YAML son la referencia principal de cada clave.

## Variables de entorno

Copia `.env.example` a `.env` en la raíz del proyecto. `.env` no va a git.

| Variable | Valor de ejemplo | Para qué |
| --- | --- | --- |
| `GITHUB_TOKEN` | — | Opcional en este fork; útil para agentes y forge. |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Activa memoria semántica (embeddings locales). Sin ella, la shortlist funciona sin Mem0 ni Qdrant. |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Modelo de embeddings; por defecto `nomic-embed-text` si falta. |
| `OLLAMA_EMBEDDING_DIMS` | `768` | Dimensiones del vector; por defecto `768` si falta. |
| `OLLAMA_CHAT_MODEL` | — | Obligatoria para generar CV y cartas adaptados. |
| `OLLAMA_CHAT_TEMPERATURE` | `0.2` | Temperatura del chat de redacción (0–2). |
| `TELEGRAM_BOT_TOKEN` | — | Con `TELEGRAM_CHAT_ID`, envía resumen de shortlist por HTTPS a Telegram. |
| `TELEGRAM_CHAT_ID` | — | Chat de destino del bot. |

Variables opcionales de Langfuse (`LANGFUSE_HOST`, claves, …) aparecen comentadas en `.env.example`; solo aplican si instalas monitoreo local con `setup-langfuse`.

Si una variable de Ollama o Telegram falta en `.env`, muchas rutas usan el valor por defecto o desactivan la función. Una variable ya definida en el entorno del proceso manda sobre la de `.env`. Carga el entorno con `uv run --env-file .env` cuando lances Jupyter o el CLI de redacción.

### Memoria semántica

- **Sin `OLLAMA_BASE_URL`:** la shortlist termina sin Mem0, Qdrant ni `data/mem0/`.
- **Con URL inválida:** la ejecución para antes de conectar con Chrome y el mensaje nombra la variable.
- **Ollama o Qdrant caídos:** la shortlist sigue; aviso de memoria no disponible en esa ejecución.

Qdrant escucha en `127.0.0.1:6334` vía `.mem0/docker-compose.yml`. Los embeddings no salen de la máquina mientras la URL apunte a localhost.

### Telegram

Requieren **las dos** variables. Solo una definida hace fallar la ejecución antes de Chrome, nombrando la que falta. El mensaje resume título, empresa, modalidad, ubicación si existe, puntuación y URL; no incluye descripción completa ni contacto de contratación. Ver `docs/dpia.md` y `docs/security.md`.