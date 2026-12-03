"""Memoria semántica con Mem0: perfil y ofertas puntuadas, con la API de OpenCode.

El chat y los embeddings van a la API de OpenCode. Los vectores van a una
instancia de Qdrant propia, separada del RAG de documentación. El contacto de
contratación no entra en ningún texto que se envíe o se guarde.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

# Mem0 lee MEM0_TELEMETRY y MEM0_DIR en tiempo de importación
# (mem0/memory/telemetry.py y mem0/memory/setup.py), así que deben fijarse antes
# de `from mem0 import Memory`. Asignación directa: RF-25 y RF-28 exigen no
# depender del entorno de la persona. MEM0_DIR deja la configuración en data/.
os.environ["MEM0_TELEMETRY"] = "False"
os.environ["MEM0_DIR"] = "data/mem0"

from mem0 import Memory  # noqa: E402

from job_helper.application.semantic_memory import OfferMemory  # noqa: E402

DEFAULT_CHAT_MODEL = "opencode-go/hy4-flash"
DEFAULT_QDRANT_URL = "http://127.0.0.1:6334"
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMS = 1536
COLLECTION_NAME = "job_helper_memory"
PROFILE_USER_ID = "job-helper-profile"
OFFERS_USER_ID = "job-helper-offers"


class AiSettingsError(Exception):
    """Falta una variable de la API de OpenCode. Nombra la variable, no su valor."""


class SemanticMemoryError(Exception):
    """Error técnico de la memoria. No incluye la clave, el perfil ni la oferta."""


@dataclass(frozen=True, slots=True)
class AiSettings:
    """Configuración de la API de OpenCode y de Qdrant para la memoria.

    La clave va con `repr=False` para que no aparezca en logs ni en errores.
    """

    base_url: str
    api_key: str = field(repr=False)
    chat_model: str = DEFAULT_CHAT_MODEL
    embedding_model: str = field(default=EMBEDDING_MODEL, init=False)
    qdrant_url: str = DEFAULT_QDRANT_URL

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> AiSettings:
        """Lee `OPENCODE_BASE_URL`, `OPENCODE_API_KEY` y `OPENCODE_CHAT_MODEL`.

        `OPENCODE_CHAT_MODEL` vale `opencode-go/hy4-flash` si no se define.
        """
        env = os.environ if environ is None else environ
        base_url = _required(env, "OPENCODE_BASE_URL")
        api_key = _required(env, "OPENCODE_API_KEY")
        chat_model = env.get("OPENCODE_CHAT_MODEL", "").strip() or DEFAULT_CHAT_MODEL
        return cls(base_url=base_url, api_key=api_key, chat_model=chat_model)


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise AiSettingsError(f"Falta la variable {name}.")
    return value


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


class Mem0SemanticMemory:
    """Satisface el puerto `SemanticMemory` de forma estructural.

    Recibe un objeto de Mem0 ya construido. Los fallos se relanzan como
    `SemanticMemoryError` sin la causa original, que puede llevar el texto.
    """

    def __init__(self, memory: _Mem0Client) -> None:
        self._memory = memory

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

        A la API de OpenCode van solo el título y la descripción, en el texto.
        El ID de LinkedIn, la empresa, la URL y el total van como metadatos
        locales de Mem0, no en el texto enviado.
        """
        try:
            result = self._memory.add(
                [{"role": "user", "content": _offer_text(record)}],
                user_id=OFFERS_USER_ID,
                metadata={
                    "linkedin_id": record.linkedin_id,
                    "company": record.company,
                    "url": record.url,
                    "total": record.total,
                },
                infer=False,
            )
        except Exception as cause:
            raise _memory_error("la oferta", cause) from None
        _stored_or_raise(result, "la oferta")


def _offer_text(record: OfferMemory) -> str:
    """Texto de la oferta que se envía a la API: solo título y descripción."""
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


def build_mem0_memory(settings: AiSettings, *, history_db_path: Path) -> Memory:
    """Construye Mem0 con la API de OpenCode para chat y embeddings, y Qdrant.

    `history_db_path` es el historial de Mem0 (RF-24): debe quedar en `data/`,
    no en `~/.mem0/` ni en `$MEM0_DIR`. La telemetría se desactiva (RF-25).
    """
    api = {"api_key": settings.api_key, "openai_base_url": settings.base_url}
    config = {
        "history_db_path": str(history_db_path),
        "llm": {
            "provider": "openai",
            "config": {"model": settings.chat_model, **api},
        },
        "embedder": {
            "provider": "openai",
            "config": {
                "model": settings.embedding_model,
                "embedding_dims": EMBEDDING_DIMS,
                **api,
            },
        },
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "collection_name": COLLECTION_NAME,
                "embedding_model_dims": EMBEDDING_DIMS,
                "url": settings.qdrant_url,
            },
        },
    }
    os.environ["MEM0_TELEMETRY"] = "False"
    return Memory.from_config(config)
