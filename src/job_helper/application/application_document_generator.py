"""Puerto de redacción asistida de CV adaptado, cartas y checklist."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.application_artifacts import (
    CanonicalCv,
    GeneratedApplicationBundle,
)
from job_helper.domain.generate_application import (
    RefetchedOfferDescription,
    SelectedOffer,
)


@runtime_checkable
class ApplicationDocumentGenerator(Protocol):
    """Genera el lote de documentos para una oferta a partir del CV y la descripción."""

    def generate(
        self,
        *,
        cv: CanonicalCv,
        detail: RefetchedOfferDescription,
        offer: SelectedOffer,
    ) -> GeneratedApplicationBundle: ...
