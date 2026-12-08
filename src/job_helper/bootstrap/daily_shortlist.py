"""Raíz de composición de la shortlist diaria (RF-13).

Único sitio donde se crean las dependencias concretas del caso de uso. No lee
`.env` ni el entorno: los ajustes de la API de OpenCode llegan ya construidos
en `ai`, o `None` si la memoria semántica está desactivada, y la página de
Playwright la abre y la cierra quien llama.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from job_helper.application.build_daily_shortlist import (
    BuildDailyShortlistCommand,
    build_daily_shortlist,
)
from job_helper.application.run_brake import RunBrake, build_run_brake
from job_helper.domain.shortlist import Shortlist
from job_helper.infrastructure.ai.offer_state import SqliteOfferStateStore
from job_helper.infrastructure.ai.semantic_memory import (
    MEM0_HISTORY_FILE,
    AiSettings,
    DisabledSemanticMemory,
    Mem0SemanticMemory,
    build_mem0_memory,
)
from job_helper.infrastructure.browser.linkedin_jobs import LinkedInJobSearch
from job_helper.infrastructure.storage.criteria import FileCriteriaSource
from job_helper.infrastructure.storage.profile import FileProfileSource
from job_helper.infrastructure.storage.run_block import FileRunBlocker
from job_helper.infrastructure.storage.run_log import JsonRunLog


def build_daily_shortlist_service(
    *,
    page: Any,
    profile_path: Path,
    criteria_path: Path,
    data_dir: Path,
    ai: AiSettings | None,
) -> Callable[[BuildDailyShortlistCommand], Shortlist]:
    """Devuelve el caso de uso `build_daily_shortlist` listo para ejecutarse.

    `page` es una página de Playwright ya abierta; Playwright no se importa aquí.
    `data_dir` se resuelve a ruta absoluta y es la raíz de todos los datos: el
    bloqueo, el registro, el estado de las ofertas y la carpeta de Mem0 (RF-03).
    Cada llamada a `new_brake` crea un freno nuevo, con su bloqueo y su registro
    en `data_dir` (RF-14).
    Con `ai=None` la memoria es `DisabledSemanticMemory`: no se construye Mem0 ni
    se crean sus ficheros.
    """
    root = data_dir.expanduser().resolve()

    def new_brake() -> RunBrake:
        return build_run_brake(
            FileRunBlocker(root / "run-block"),
            JsonRunLog(root / "runs.jsonl"),
        )

    return build_daily_shortlist(
        profile=FileProfileSource(profile_path),
        criteria=FileCriteriaSource(criteria_path),
        offers=LinkedInJobSearch(page),
        states=SqliteOfferStateStore(root / "offer-state.sqlite"),
        memory=DisabledSemanticMemory()
        if ai is None
        else Mem0SemanticMemory(
            build_mem0_memory(ai, data_dir=root),
            history_db_path=root / MEM0_HISTORY_FILE,
        ),
        new_brake=new_brake,
    )
