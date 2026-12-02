"""Puerto de fuente de ofertas recolectadas de solo lectura."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from job_helper.application.run_brake import RunBrake
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.volume_budget import VolumeBudget


@runtime_checkable
class OfferSource(Protocol):
    """Fuente de ofertas del lado de la aplicación.

    Cualquier adaptador que recorra búsquedas, abra el detalle de las
    tarjetas aptas con freno y presupuesto, y emita las ofertas que
    superan el filtro lo satisface de forma estructural, sin herencia
    nominal.
    """

    def collect_offers(
        self,
        urls: Iterable[str],
        *,
        criteria: Criteria,
        seen_ids: frozenset[str],
        brake: RunBrake,
        budget: VolumeBudget,
    ) -> tuple[tuple[JobOffer, ...], VolumeBudget]:
        """Devuelve las ofertas abiertas que superaron el filtro, en orden
        del documento, y el presupuesto final."""
        ...
