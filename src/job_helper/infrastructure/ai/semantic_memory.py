"""Memoria semántica con Mem0: perfil y ofertas puntuadas, con Ollama local.

Los embeddings los calcula Ollama en la máquina de la persona y Mem0 se llama
sin inferencia. Los vectores van a una instancia de Qdrant propia, separada del
RAG de documentación. El contacto de contratación no entra en ningún texto que
se guarde.

La memoria es opcional: sin `OLLAMA_BASE_URL`, `DisabledSemanticMemory` ocupa
su lugar y no guarda ni envía nada.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import urlparse

from job_helper.application.semantic_memory import OfferMemory, SemanticMemory

if TYPE_CHECKING:
    from mem0 import Memory

DEFAULT_QDRANT_URL = "http://127.0.0.1:6334"
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"
DEFAULT_EMBEDDING_DIMS = 768
COLLECTION_PREFIX = "job_helper_memory"
# Mem0 construye un cliente de chat aunque nada lo llame: va a un endpoint
# compatible de Ollama con una clave de relleno que no es un secreto.
CHAT_MODEL = "llama3.2"
PLACEHOLDER_KEY = "not-a-secret"
PROFILE_USER_ID = "job-helper-profile"
OFFERS_USER_ID = "job-helper-offers"
MEM0_SUBDIR = "mem0"
MEM0_HISTORY_FILE = "mem0_history.db"
MEMORY_LOGGER_NAME = "job_helper.memory"
# Tope de `get_all` de Mem0: no pagina, así que el borrado lista hasta este número.
_LIST_LIMIT = 10_000


class MemorySettingsError(Exception):
    """Una variable de la memoria falta o no es válida. No incluye su valor."""


class SemanticMemoryError(Exception):
    """Error técnico de la memoria. No incluye perfil, oferta ni configuración."""


@dataclass(frozen=True, slots=True)
class MemorySettings:
    """Configuración de Ollama (embeddings) y de Qdrant para la memoria."""

    base_url: str
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    embedding_dims: int = DEFAULT_EMBEDDING_DIMS
    qdrant_url: str = DEFAULT_QDRANT_URL

    def __post_init__(self) -> None:
        """Valida los ajustes antes de que cualquier caso de uso abra LinkedIn.

        La validación no abre red. Los mensajes nombran el campo y nunca su valor.
        """
        if not _is_http_url(self.base_url):
            raise MemorySettingsError(
                "OLLAMA_BASE_URL no es una URL http o https válida."
            )
        if not _is_http_url(self.qdrant_url):
            raise MemorySettingsError("qdrant_url no es una URL http o https válida.")
        if (
            isinstance(self.embedding_dims, bool)
            or not isinstance(self.embedding_dims, int)
            or self.embedding_dims <= 0
        ):
            raise MemorySettingsError("OLLAMA_EMBEDDING_DIMS no es un entero positivo.")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> MemorySettings:
        """Lee `OLLAMA_BASE_URL`, `OLLAMA_EMBEDDING_MODEL` y `OLLAMA_EMBEDDING_DIMS`.

        El modelo vale `nomic-embed-text` y las dimensiones 768 si faltan o
        están en blanco.
        """
        env = os.environ if environ is None else environ
        base_url = _required(env, "OLLAMA_BASE_URL")
        model = env.get("OLLAMA_EMBEDDING_MODEL", "").strip() or DEFAULT_EMBEDDING_MODEL
        raw_dims = env.get("OLLAMA_EMBEDDING_DIMS", "").strip()
        if not raw_dims:
            dims = DEFAULT_EMBEDDING_DIMS
        elif raw_dims.isascii() and raw_dims.isdecimal():
            dims = int(raw_dims)
        else:
            raise MemorySettingsError("OLLAMA_EMBEDDING_DIMS no es un entero positivo.")
        return cls(base_url=base_url, embedding_model=model, embedding_dims=dims)

    @classmethod
    def optional_from_env(
        cls, environ: Mapping[str, str] | None = None
    ) -> MemorySettings | None:
        """Devuelve `None` si `OLLAMA_BASE_URL` falta o está en blanco.

        Con valor, lee y valida como `from_env`.
        """
        env = os.environ if environ is None else environ
        if not env.get("OLLAMA_BASE_URL", "").strip():
            return None
        return cls.from_env(env)


def collection_name(settings: MemorySettings) -> str:
    """Nombre de la colección de Qdrant: `job_helper_memory_<modelo>_<dims>`.

    El modelo va en minúsculas y cada carácter fuera de `a-z`, `0-9` y `-` se
    sustituye por `_`.
    """
    model = re.sub(r"[^a-z0-9-]", "_", settings.embedding_model.lower())
    return f"{COLLECTION_PREFIX}_{model}_{settings.embedding_dims}"


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise MemorySettingsError(f"Falta la variable {name}.")
    return value


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.hostname)


class _Mem0Client(Protocol):
    """Lo que la memoria usa de Mem0; `mem0.Memory` lo cumple de forma estructural."""

    def add(
        self,
        messages: list[dict[str, str]],
        *,
        user_id: str,
        metadata: dict[str, Any] | None = None,
        infer: bool = True,
    ) -> Any: ...

    def delete_all(self, *, user_id: str) -> Any: ...

    def get_all(
        self,
        *,
        filters: dict[str, Any],
        top_k: int,
        show_expired: bool = False,
    ) -> Any: ...

    def delete(self, memory_id: str) -> Any: ...


class DisabledSemanticMemory:
    """Satisface el puerto `SemanticMemory` sin guardar nada ni cargar Mem0."""

    def remember_profile(self, text: str) -> None:
        """Descarta el perfil."""

    def remember_offer(self, record: OfferMemory) -> None:
        """Descarta la oferta."""

    def forget_offers_saved_before(self, cutoff: datetime) -> int:
        """No hay ofertas guardadas: devuelve 0."""
        return 0


class Mem0SemanticMemory:
    """Satisface el puerto `SemanticMemory` de forma estructural.

    Recibe un objeto de Mem0 ya construido. `history_db_path` es el historial
    SQLite de Mem0: el borrado de ofertas quita ahí sus filas, porque Mem0 no
    tiene API para ello. `clock` fija `saved_at`. Los fallos se relanzan como
    `SemanticMemoryError` sin la causa original, que puede llevar el texto.
    """

    def __init__(
        self,
        memory: _Mem0Client,
        *,
        history_db_path: Path | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._memory = memory
        self._history_db_path = history_db_path
        self._clock = clock if clock is not None else _utc_now

    def remember_profile(self, text: str) -> None:
        """Borra el registro previo del perfil y guarda `text` sin inferencia."""
        try:
            self._memory.delete_all(user_id=PROFILE_USER_ID)
            result = self._memory.add(
                [{"role": "user", "content": text}],
                user_id=PROFILE_USER_ID,
                infer=False,
            )
        except Exception as cause:
            raise _memory_error("el perfil", cause) from None
        _stored_or_raise(result, "el perfil")

    def remember_offer(self, record: OfferMemory) -> None:
        """Guarda la oferta puntuada, sin contacto de contratación.

        Al texto van solo el título y la descripción, en el texto.
        El ID de LinkedIn, la empresa, la URL, el total y la fecha de guardado
        (`saved_at`, UTC, ISO 8601) van como metadatos locales de Mem0.
        """
        saved_at = _format_utc(self._clock())
        try:
            result = self._memory.add(
                [{"role": "user", "content": _offer_text(record)}],
                user_id=OFFERS_USER_ID,
                metadata={
                    "linkedin_id": record.linkedin_id,
                    "company": record.company,
                    "url": record.url,
                    "total": record.total,
                    "saved_at": saved_at,
                },
                infer=False,
            )
        except Exception as cause:
            raise _memory_error("la oferta", cause) from None
        _stored_or_raise(result, "la oferta")

    def forget_offers_saved_before(self, cutoff: datetime) -> int:
        """Suprime las ofertas con `saved_at` anterior a `cutoff`.

        Por cada oferta: borra su vector en Qdrant con `delete` y quita sus
        filas del historial de Mem0 (`memory_id`). Las ofertas sin `saved_at`
        legible no se tocan ni se cuentan. El perfil no entra en el filtro.
        Un fallo a mitad deja suprimidas las ya borradas; repetir es seguro.
        """
        removed = 0
        try:
            listed = self._memory.get_all(
                filters={"user_id": OFFERS_USER_ID},
                top_k=_LIST_LIMIT,
                show_expired=True,
            )
            for item in _items(listed):
                saved_at = _saved_at(item)
                if saved_at is None or saved_at >= cutoff:
                    continue
                self._memory.delete(item["id"])
                self._forget_history(item["id"])
                removed += 1
        except Exception as cause:
            raise SemanticMemoryError(
                "La memoria semántica no pudo borrar las ofertas antiguas "
                f"({type(cause).__name__})."
            ) from None
        return removed

    def _forget_history(self, memory_id: str) -> None:
        """Quita del historial SQLite de Mem0 las filas de `memory_id`.

        Mem0 no expone el historial por API; la tabla `history` existe desde
        `mem0ai==2.2.1` (mem0/memory/storage.py). Si no hay archivo o tabla, no
        hay nada que quitar.
        """
        path = self._history_db_path
        if path is None or not path.exists():
            return
        connection = sqlite3.connect(path)
        try:
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='history'"
            ).fetchone()
            if exists:
                connection.execute(
                    "DELETE FROM history WHERE memory_id = ?", (memory_id,)
                )
                connection.commit()
        finally:
            connection.close()


class BestEffortSemanticMemory:
    """Envuelve una memoria y deja de guardar tras el primer fallo.

    `remember_profile` y `remember_offer` delegan; ante `SemanticMemoryError`
    emiten un solo aviso (solo el tipo de error) y pasan a no hacer nada. El
    borrado delega sin capturar. Una instancia vale para una ejecución.
    """

    def __init__(
        self, inner: SemanticMemory, *, logger: logging.Logger | None = None
    ) -> None:
        self._inner = inner
        self._logger = (
            logger if logger is not None else logging.getLogger(MEMORY_LOGGER_NAME)
        )
        self._failed = False

    def remember_profile(self, text: str) -> None:
        """Guarda el perfil o, si falla, omite la memoria el resto de la ejecución."""
        if self._failed:
            return
        try:
            self._inner.remember_profile(text)
        except SemanticMemoryError as error:
            self._degrade(error)

    def remember_offer(self, record: OfferMemory) -> None:
        """Guarda la oferta o, si falla, omite la memoria el resto de la ejecución."""
        if self._failed:
            return
        try:
            self._inner.remember_offer(record)
        except SemanticMemoryError as error:
            self._degrade(error)

    def forget_offers_saved_before(self, cutoff: datetime) -> int:
        """Delega en la memoria envuelta; sus fallos salen como error."""
        return self._inner.forget_offers_saved_before(cutoff)

    def _degrade(self, error: SemanticMemoryError) -> None:
        self._failed = True
        warn_memory_unavailable(self._logger, error)


def warn_memory_unavailable(logger: logging.Logger, error: SemanticMemoryError) -> None:
    """Avisa de que la memoria no está disponible y se omite en esta ejecución.

    Solo lleva el texto del error de la memoria, que ya se limita al tipo de
    excepción.
    """
    logger.warning(
        "Memoria semántica no disponible; se omite en esta ejecución. %s", error
    )


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_utc(moment: datetime) -> str:
    """ISO 8601 en UTC con sufijo `Z`, sin fracciones de segundo."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _items(listed: Any) -> list[Mapping[str, Any]]:
    results = listed.get("results") if isinstance(listed, Mapping) else None
    if not isinstance(results, list):
        raise SemanticMemoryError(
            "La memoria semántica no devolvió la lista de ofertas."
        )
    return [item for item in results if isinstance(item, Mapping) and item.get("id")]


def _saved_at(item: Mapping[str, Any]) -> datetime | None:
    """Lee `saved_at` de los metadatos; None si falta, no se lee o no tiene zona."""
    metadata = item.get("metadata")
    if not isinstance(metadata, Mapping):
        return None
    raw = metadata.get("saved_at")
    if not isinstance(raw, str):
        return None
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _offer_text(record: OfferMemory) -> str:
    """Texto de la oferta que se guarda: solo título y descripción."""
    description = record.description or "Sin descripción."
    return "\n".join([f"Título: {record.title}", f"Descripción: {description}"])


def _memory_error(subject: str, cause: BaseException) -> SemanticMemoryError:
    return SemanticMemoryError(
        f"La memoria semántica no pudo guardar {subject} ({type(cause).__name__})."
    )


def _stored_or_raise(result: Any, subject: str) -> None:
    """Falla si Mem0 no devuelve ningún resultado con ID para el dato guardado."""
    results = result.get("results") if isinstance(result, Mapping) else None
    if not isinstance(results, list) or not any(
        isinstance(item, Mapping) and item.get("id") for item in results
    ):
        raise SemanticMemoryError(
            f"La memoria semántica no confirmó que guardó {subject}."
        )


def build_mem0_memory(settings: MemorySettings, *, data_dir: Path) -> Memory:
    """Construye Mem0 con el embedder `ollama` y Qdrant.

    La carpeta de Mem0 (`config.json` y el resto de sus artefactos) es
    `data_dir/mem0` y el historial es `data_dir/MEM0_HISTORY_FILE`. Ninguno cae
    en `~/.mem0/` ni en el directorio de trabajo. La telemetría se desactiva.

    El chat de Mem0 no se usa, pero Mem0 lo construye: va con el proveedor
    `openai` apuntando a `<OLLAMA_BASE_URL>/v1` y una clave de relleno.

    `data_dir` debe ser absoluto. Si no se puede crear la carpeta, el `OSError`
    se relanza como `SemanticMemoryError` sin la ruta y sin causa encadenada
    (`from None`); igual cualquier fallo de `Memory.from_config` (Ollama o
    Qdrant caídos, modelo ausente), con solo el tipo de error.
    """
    if not data_dir.is_absolute():
        raise SemanticMemoryError("La carpeta de datos de la memoria no es absoluta.")
    mem0_dir = data_dir / MEM0_SUBDIR
    try:
        mem0_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise SemanticMemoryError(
            "No se pudo crear la carpeta de la memoria semántica."
        ) from None
    memory_class = _load_mem0_class(mem0_dir)

    config = {
        "history_db_path": str(data_dir / MEM0_HISTORY_FILE),
        "llm": {
            "provider": "openai",
            "config": {
                "model": CHAT_MODEL,
                "api_key": PLACEHOLDER_KEY,
                "openai_base_url": f"{settings.base_url.rstrip('/')}/v1",
            },
        },
        "embedder": {
            "provider": "ollama",
            "config": {
                "model": settings.embedding_model,
                "ollama_base_url": settings.base_url,
                "embedding_dims": settings.embedding_dims,
            },
        },
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "collection_name": collection_name(settings),
                "embedding_model_dims": settings.embedding_dims,
                "url": settings.qdrant_url,
            },
        },
    }
    try:
        return memory_class.from_config(config)
    except Exception as cause:
        raise SemanticMemoryError(
            f"La memoria semántica no pudo construirse ({type(cause).__name__})."
        ) from None


def _load_mem0_class(mem0_dir: Path) -> type[Memory]:
    """Importa `Memory` con `MEM0_DIR` y `MEM0_TELEMETRY` ya fijados.

    Mem0 lee `MEM0_TELEMETRY` y `MEM0_DIR` en su primera importación del proceso
    (mem0/memory/telemetry.py y mem0/memory/setup.py). Por eso el import va aquí
    y no en la cabecera del módulo: importar `job_helper` no crea ficheros de
    Mem0 ni carga `mem0`. La asignación es directa, sin depender del entorno de
    la persona (RF-25, RF-28).

    Limitación: la primera composición del proceso fija la carpeta. Una
    composición posterior con otro `data_dir` reutiliza el módulo ya importado,
    así que la carpeta de `config.json` sigue siendo la primera.
    """
    os.environ["MEM0_TELEMETRY"] = "False"
    os.environ["MEM0_DIR"] = str(mem0_dir)
    from mem0 import Memory as MemoryClass

    return MemoryClass
