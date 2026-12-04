"""Adaptador de solo lectura para recolectar ofertas de LinkedIn: tarjetas y detalle.

Recorre búsquedas, extrae tarjetas, descarta con los criterios antes de abrir,
abre el detalle de las aptas con freno y pausas de lectura y refiltra la oferta
enriquecida. Desplaza con la rueda del ratón, no con JavaScript inyectado, para
no añadir señales de automatización. No teclea, no hace clic, no inicia sesión
ni escribe en la página.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Final

from job_helper.application.run_brake import RunBrake
from job_helper.domain.criteria import Criteria
from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.exclusion import exclude_offer
from job_helper.domain.human_pacer import (
    between_steps_delay,
    reading_delay,
    startup_delay,
)
from job_helper.domain.job_card import extract_job_cards
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_detail import extract_offer_detail
from job_helper.domain.volume_budget import (
    HARD_MAX_OFFERS_OPENED,
    HARD_MAX_PROFILES_VISITED,
    HARD_MAX_SEARCHES,
    VolumeBudget,
)
from job_helper.infrastructure.browser.sleep import sleep

_DEFAULT_WAIT_UNTIL: Final = "domcontentloaded"
_DEFAULT_TIMEOUT_MS: Final = 20_000


class LinkedInJobSearch:
    """Recolecta ofertas de LinkedIn de solo lectura sobre una página Playwright."""

    def __init__(
        self,
        page: Any,
        *,
        sleeper: Callable[[float], None] = sleep,
        scroll_steps: int = 3,
        scroll_pixels: int = 800,
        wait_until: str = _DEFAULT_WAIT_UNTIL,
        timeout_ms: int = _DEFAULT_TIMEOUT_MS,
    ) -> None:
        self._page = page
        self._sleeper = sleeper
        self._scroll_steps = scroll_steps
        self._scroll_pixels = scroll_pixels
        self._wait_until = wait_until
        self._timeout_ms = timeout_ms

    def _observe(self, brake: RunBrake, content: str) -> None:
        """Comprueba el freno con la URL, el título, el contenido y los frames vivos.

        Las URLs de los frames solo viven en memoria durante la observación: no
        se guardan en el registro, en los errores ni en ningún log.
        """
        frame_urls = tuple(frame.url for frame in self._page.frames)
        brake.observe(
            url=str(self._page.url),
            title=self._page.title(),
            content=content,
            frame_urls=frame_urls,
        )

    def collect_cards(self, url: str, *, brake: RunBrake) -> tuple[JobOffer, ...]:
        """Navega, comprueba el freno, desplaza y extrae sin escribir en la página."""
        self._page.goto(url, wait_until=self._wait_until, timeout=self._timeout_ms)
        self._page.wait_for_load_state(self._wait_until, timeout=self._timeout_ms)
        text = self._page.content()
        self._observe(brake, text)

        self._sleeper(startup_delay())
        for _ in range(self._scroll_steps):
            self._page.mouse.wheel(0, self._scroll_pixels)
            self._sleeper(between_steps_delay())

        self._page.wait_for_load_state(self._wait_until, timeout=self._timeout_ms)
        self._observe(brake, self._page.content())
        self._sleeper(reading_delay(text))
        return extract_job_cards(text)

    def open_offer(self, card: JobOffer, *, brake: RunBrake) -> JobOffer:
        """Abre el detalle de la tarjeta de solo lectura y enriquece la oferta.

        Navega a `card.url`, espera la carga, comprueba el freno con la URL, el
        título, el contenido y los frames reales de la página, duerme
        `reading_delay`, desplaza con la rueda, espera la carga y comprueba el
        freno otra vez con el contenido y los frames frescos. La extracción usa
        el HTML de la primera lectura; la segunda solo alimenta la detección. No
        toca el presupuesto: quien cuenta las aperturas es el flujo de recolección.
        """
        self._page.goto(card.url, wait_until=self._wait_until, timeout=self._timeout_ms)
        self._page.wait_for_load_state(self._wait_until, timeout=self._timeout_ms)
        text = self._page.content()
        self._observe(brake, text)

        self._sleeper(reading_delay(text))
        self._page.mouse.wheel(0, self._scroll_pixels)
        self._page.wait_for_load_state(self._wait_until, timeout=self._timeout_ms)
        self._observe(brake, self._page.content())
        detail = extract_offer_detail(text)
        return card.model_copy(
            update={
                "description": detail.description,
                "hiring_contact": detail.hiring_contact,
                "company_trust_signals": detail.company_trust_signals,
                "company_size": detail.company_size,
            }
        )

    def collect_offers(
        self,
        urls: Iterable[str],
        *,
        criteria: Criteria,
        seen_ids: frozenset[str],
        brake: RunBrake,
        budget: VolumeBudget,
    ) -> tuple[tuple[JobOffer, ...], VolumeBudget]:
        """Abre el detalle de las tarjetas aptas y devuelve ofertas y presupuesto.

        Deduplica contra `seen_ids` sin mutarlo, descarta antes de abrir con
        `exclude_offer`, cuenta `record_offer_opened` solo por apertura real y
        refiltra la oferta enriquecida: la descartada por el segundo filtro
        conserva consumida su apertura. `RiskDetectedError`, `RunBlockedError`
        y los errores técnicos de la página se propagan sin silenciarse.
        """
        effective_budget = _clamped_budget(budget)
        cards: list[JobOffer] = []

        for url in urls:
            if effective_budget.search_limit_reached():
                break
            cards.extend(self.collect_cards(url, brake=brake))
            effective_budget = effective_budget.record_search()

        emitted: list[JobOffer] = []
        for candidate in deduplicate_offers(cards, seen_ids):
            if effective_budget.offer_limit_reached():
                break
            if exclude_offer(candidate, criteria).discarded:
                continue
            offer = self.open_offer(candidate, brake=brake)
            effective_budget = effective_budget.record_offer_opened()
            if exclude_offer(offer, criteria).discarded:
                continue
            emitted.append(offer)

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
