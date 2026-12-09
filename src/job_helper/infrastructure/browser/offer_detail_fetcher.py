"""Adaptador de refetch del detalle visible de una oferta en LinkedIn."""

from __future__ import annotations

from job_helper.application.run_brake import RunBrake
from job_helper.domain.generate_application import (
    RefetchedOfferDescription,
    SelectedOffer,
)
from job_helper.infrastructure.browser.linkedin_jobs import LinkedInJobSearch


class LinkedInOfferDetailFetcher:
    """Vuelve a abrir la oferta con `LinkedInJobSearch` y devuelve la descripción."""

    def __init__(self, search: LinkedInJobSearch) -> None:
        self._search = search

    def fetch_detail(
        self, *, offer: SelectedOffer, brake: RunBrake
    ) -> RefetchedOfferDescription:
        description = self._search.refetch_description(url=offer.url, brake=brake)
        return RefetchedOfferDescription(
            linkedin_id=offer.linkedin_id,
            title=offer.title,
            company=offer.company,
            url=offer.url,
            description=description,
        )
