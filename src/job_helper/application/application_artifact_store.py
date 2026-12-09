"""Puerto de escritura de artefactos Markdown bajo `data/applications/`."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.application_artifacts import GeneratedApplicationBundle


@runtime_checkable
class ApplicationArtifactStore(Protocol):
    """Escribe o sobrescribe los ficheros de una oferta y devuelve sus rutas."""

    def write(self, bundle: GeneratedApplicationBundle) -> tuple[str, ...]: ...
