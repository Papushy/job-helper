"""Presupuesto de volumen para búsquedas, ofertas y perfiles."""

from __future__ import annotations

from job_helper.domain.criteria import Limits
from job_helper.domain.model import DomainModel


class VolumeBudget(DomainModel):
    searches: int
    offers_opened: int
    profiles_visited: int
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int

    def record_search(self) -> VolumeBudget:
        return self.model_copy(update={"searches": self.searches + 1})

    def record_offer_opened(self) -> VolumeBudget:
        return self.model_copy(update={"offers_opened": self.offers_opened + 1})

    def record_profile_visited(self) -> VolumeBudget:
        return self.model_copy(update={"profiles_visited": self.profiles_visited + 1})

    def search_limit_reached(self) -> bool:
        return self.searches >= self.max_searches

    def offer_limit_reached(self) -> bool:
        return self.offers_opened >= self.max_offers_opened

    def profile_limit_reached(self) -> bool:
        return self.profiles_visited >= self.max_profiles_visited


def volume_budget(limits: Limits) -> VolumeBudget:
    return VolumeBudget(
        searches=0,
        offers_opened=0,
        profiles_visited=0,
        max_searches=limits.max_searches,
        max_offers_opened=limits.max_offers_opened,
        max_profiles_visited=limits.max_profiles_visited,
    )
