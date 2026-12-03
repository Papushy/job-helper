"""Puerto del estado de las ofertas, identificadas por su ID de LinkedIn."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.offer_state import OfferState


@runtime_checkable
class OfferStateStore(Protocol):
    """Guarda el estado de cada oferta y devuelve los IDs ya conocidos.

    `load_known_ids` cubre todos los estados, sin límite de página.
    `mark_state` escribe un estado; esta entrega solo usa `visto`.
    """

    def load_known_ids(self) -> frozenset[str]: ...

    def mark_state(self, linkedin_id: str, state: OfferState) -> None: ...
