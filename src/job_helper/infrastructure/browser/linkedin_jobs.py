"""Adaptador de solo lectura para recolectar tarjetas de ofertas de LinkedIn."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Final

from job_helper.application.run_brake import RunBrake
from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.human_pacer import (
    between_steps_delay,
    reading_delay,
    startup_delay,
)
from job_helper.domain.job_card import extract_job_cards
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.volume_budget import (
    HARD_MAX_OFFERS_OPENED,
    HARD_MAX_PROFILES_VISITED,
    HARD_MAX_SEARCHES,
    VolumeBudget,
)
from job_helper.infrastructure.browser.sleep import sleep

_SCROLL_SCRIPT: Final = "(pixels) => window.scrollBy(0, pixels)"


class LinkedInJobSearch:
    """Recolecta ofertas mínimas de una página Playwright sin actuar en LinkedIn."""

    def __init__(
        self,
        page: Any,
        *,
        sleeper: Callable[[float], None] = sleep,
        scroll_steps: int = 3,
        scroll_pixels: int = 800,
        wait_until: str = "load",
        scroll_script: str = _SCROLL_SCRIPT,
    ) -> None:
        self._page = page
        self._sleeper = sleeper
        self._scroll_steps = scroll_steps
        self._scroll_pixels = scroll_pixels
        self._wait_until = wait_until
        self._scroll_script = scroll_script

    def collect_cards(self, url: str, *, brake: RunBrake) -> tuple[JobOffer, ...]:
        """Navega, comprueba el freno, desplaza y extrae sin escribir en la página."""
        self._page.goto(url, wait_until=self._wait_until)
        self._page.wait_for_load_state(self._wait_until)
        brake.observe(url=str(self._page.url), title=self._page.title())

        self._sleeper(startup_delay())
        for _ in range(self._scroll_steps):
            self._page.evaluate(self._scroll_script, self._scroll_pixels)
            self._sleeper(between_steps_delay())

        self._page.wait_for_load_state(self._wait_until)
        text = self._page.content()
        self._sleeper(reading_delay(text))
        return extract_job_cards(self._page.content())

    def collect_offers(
        self,
        urls: Iterable[str],
        *,
        brake: RunBrake,
        budget: VolumeBudget,
    ) -> tuple[tuple[JobOffer, ...], VolumeBudget]:
        """Recolecta ofertas deduplicadas y devuelve el presupuesto actualizado."""
        effective_budget = _clamped_budget(budget)
        cards: list[JobOffer] = []

        for url in urls:
            if effective_budget.search_limit_reached():
                break
            cards.extend(self.collect_cards(url, brake=brake))
            effective_budget = effective_budget.record_search()

        offers = list(deduplicate_offers(cards, set()))
        emitted: list[JobOffer] = []
        for offer in offers:
            if effective_budget.offer_limit_reached():
                break
            emitted.append(offer)
            effective_budget = effective_budget.record_offer_opened()

        return tuple(emitted), effective_budget


def _clamped_budget(budget: VolumeBudget) -> VolumeBudget:
    return budget.model_copy(
        update={
            "max_searches": _clamp(budget.max_searches, HARD_MAX_SEARCHES),
            "max_offers_opened": _clamp(
                budget.max_offers_opened, HARD_MAX_OFFERS_OPENED
            ),
            "max_profiles_visited": _clamp(
                budget.max_profiles_visited, HARD_MAX_PROFILES_VISITED
            ),
        }
    )


def _clamp(value: int, hard_max: int) -> int:
    return min(max(value, 0), hard_max)
