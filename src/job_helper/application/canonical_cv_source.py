"""Puerto de lectura del CV canónico local."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.application_artifacts import CanonicalCv


@runtime_checkable
class CanonicalCvSource(Protocol):
    """Devuelve el CV canónico. Un fallo de carga lanza `DomainError`."""

    def load(self) -> CanonicalCv: ...
