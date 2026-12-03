"""Puerto de lectura de los criterios locales."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.criteria import Criteria


@runtime_checkable
class CriteriaSource(Protocol):
    """Devuelve los criterios ya validados. Un fallo de carga lanza error técnico."""

    def load(self) -> Criteria: ...
