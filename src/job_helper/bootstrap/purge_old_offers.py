"""Raíz de composición del borrado manual de ofertas (RF-06).

Solo la compone quien llama a `build_purge_old_offers_service`; la shortlist no
la usa (RF-07). No lee el entorno: los ajustes llegan ya construidos en
`memory_settings`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from job_helper.application.purge_old_offers import (
    PurgeOldOffersCommand,
    PurgeOldOffersResult,
    purge_old_offers,
)
from job_helper.infrastructure.ai.semantic_memory import (
    MEM0_HISTORY_FILE,
    Mem0SemanticMemory,
    MemorySettings,
    build_mem0_memory,
)


def build_purge_old_offers_service(
    *,
    data_dir: Path,
    memory_settings: MemorySettings,
) -> Callable[[PurgeOldOffersCommand], PurgeOldOffersResult]:
    """Devuelve el caso de uso `purge_old_offers` listo para ejecutarse.

    `data_dir` se resuelve a ruta absoluta y es la misma raíz que usa la
    shortlist: la memoria y su historial salen de ahí (RF-03).
    """
    root = data_dir.expanduser().resolve()
    memory = Mem0SemanticMemory(
        build_mem0_memory(memory_settings, data_dir=root),
        history_db_path=root / MEM0_HISTORY_FILE,
    )
    return purge_old_offers(
        memory=memory,
        clock=lambda: datetime.now(timezone.utc),
    )
