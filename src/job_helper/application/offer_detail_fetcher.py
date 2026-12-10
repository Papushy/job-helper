"""Puerto de refetch del detalle visible de una oferta en LinkedIn."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.application.run_brake import RunBrake
from job_helper.domain.generate_application import (
    RefetchedOfferDescription,
    SelectedOffer,
)


@runtime_checkable
class OfferDetailFetcher(Protocol):
    """Vuelve a abrir la oferta y devuelve la descripción, sin contacto."""

    def fetch_detail(
        self,
        *,
        offer: SelectedOffer,
        brake: RunBrake,
    ) -> RefetchedOfferDescription: ...
