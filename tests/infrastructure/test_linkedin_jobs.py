"""Pruebas de `LinkedInJobSearch` con dobles de página y HTML en fixture.

Sin red ni LinkedIn real; `HumanPacer` con semilla + `sleep` fake; `RunBrake`
con `RunBlocker`/`RunLogWriter` dobles en memoria y reloj falso; señales de
riesgo simuladas. Escenarios 7, 8, 14-16, 18-24 de la spec (TASK-05), con los
tests de `collect_offers` adaptados a la semántica nueva (TASK-04): pre-filtro
con `exclude_offer`, deduplicación con `seen_ids`, apertura real del detalle
contada con `record_offer_opened` y segundo filtro. Tests de apertura de
ofertas (TASK-07): escenarios 1, 2, 5-7 y 9 y casos CB-02 a CB-05 con los
fixtures `linkedin_job_detail.html` y `linkedin_job_detail_no_team.html`.
Solo lectura: nada escrito en la página, sin `click`, sin login, sin
perfiles; el detalle de la oferta se
abre de solo lectura; límites duros 3/30/3; `fit_threshold` no transportado;
URL registrada sin consulta ni fragmento; nada persistido salvo el freno.
"""

from __future__ import annotations

import dataclasses
import inspect
import json
import random
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.browser_session import BrowserSession
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBlockedError,
    RunBrake,
    build_run_brake,
)
from job_helper.application.run_log_writer import RunLogEntry
from job_helper.domain.criteria import (
    CompanySize,
    Criteria,
    Exclusions,
    Limits,
    Preferences,
    Rubric,
    Rules,
    SalaryPreference,
    Search,
)
from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.human_pacer import (
    between_steps_delay,
    reading_delay,
    startup_delay,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.risk_signal import RiskSignal, detect_risk
from job_helper.domain.seniority import Seniority
from job_helper.domain.volume_budget import (
    HARD_MAX_OFFERS_OPENED,
    HARD_MAX_PROFILES_VISITED,
    HARD_MAX_SEARCHES,
    VolumeBudget,
    volume_budget,
)
from job_helper.infrastructure.browser.chrome_session import ChromeSession
from job_helper.infrastructure.browser.linkedin_jobs import LinkedInJobSearch
from job_helper.infrastructure.browser.port_lease import LocalPortLease
from job_helper.infrastructure.browser.sleep import sleep

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

_NOW = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
_SEED = 2026
_SCROLL_STEPS = 3
_SCROLL_PIXELS = 800
_SEARCH_URL = "https://www.linkedin.com/jobs/search/?keywords=backend"
_TITLE = "Empleos de backend | LinkedIn"

# Textos visibles que extrae la regla de dominio de los fixtures nuevos.
_DETAIL_DESCRIPTION = (
    "Construir tuberías de datos en Python y orquestar flujos con Airflow. "
    "Python SQL Requiere asistencia presencial a la oficina dos días por "
    "semana."
)
_DETAIL_CONTACT = "Nuria Vega · Responsable de selección Iván Cordero · Talento técnico"
_NO_TEAM_DESCRIPTION = "Analizar métricas de producto en SQL y Python."

# Métodos de Playwright que nunca deben usarse: nada escrito, sin acciones ni
# login, sin perfiles; el detalle de la oferta solo se navega y se lee.
_FORBIDDEN_PAGE_CALLS = frozenset(
    {
        "fill",
        "type",
        "press",
        "press_sequentially",
        "click",
        "dblclick",
        "check",
        "uncheck",
        "select_option",
        "set_input_files",
        "tap",
        "hover",
        "drag_to",
        "dispatch_event",
        "focus",
        "blur",
        "keyboard",
        "set_content",
        "insert_text",
        "screenshot",
        "pdf",
        "expect_navigation",
        "wait_for_timeout",
    }
)

Event = tuple[Any, ...]


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _limits(**overrides: int) -> Limits:
    base: dict[str, int] = {
        "max_searches": HARD_MAX_SEARCHES,
        "max_offers_opened": HARD_MAX_OFFERS_OPENED,
        "max_profiles_visited": HARD_MAX_PROFILES_VISITED,
        "fit_threshold": 70,
    }
    base.update(overrides)
    return Limits(**base)


def _budget(**overrides: int) -> VolumeBudget:
    base: dict[str, int] = {
        "searches": 0,
        "offers_opened": 0,
        "profiles_visited": 0,
        "max_searches": HARD_MAX_SEARCHES,
        "max_offers_opened": HARD_MAX_OFFERS_OPENED,
        "max_profiles_visited": HARD_MAX_PROFILES_VISITED,
    }
    base.update(overrides)
    return VolumeBudget(**base)


def _many_cards_html(count: int, *, start: int = 1000) -> str:
    items = "".join(
        f'<li><a href="/jobs/view/{start + index}">Oferta {index}</a>'
        f"<span>Empresa {index}</span><span>Madrid</span></li>"
        for index in range(count)
    )
    return f"<ul>{items}</ul>"


def _cards_html(cards: tuple[tuple[str, str, str], ...]) -> str:
    """Página de búsqueda ficticia: (id, título, empresa) por tarjeta."""
    items = "".join(
        f'<li><a href="/jobs/view/{linkedin_id}">{title}</a>'
        f"<span>{company}</span><span>Madrid</span></li>"
        for linkedin_id, title, company in cards
    )
    return f"<ul>{items}</ul>"


def _view_url(linkedin_id: str) -> str:
    return f"https://www.linkedin.com/jobs/view/{linkedin_id}"


class MouseDouble:
    """Doble de `page.mouse`; la rueda genera eventos reales del navegador."""

    def __init__(self, page: "PageDouble") -> None:
        self._page = page

    def wheel(self, delta_x: int, delta_y: int) -> None:
        self._page.wheel_calls.append((delta_x, delta_y))
        self._page.events.append(("wheel", delta_x, delta_y))


class FrameDouble:
    """Doble de Playwright `Frame`: solo expone la URL que lee el adaptador."""

    def __init__(self, url: str) -> None:
        self.url = url


class PageDouble:
    """Doble de Playwright `Page`; sin red; método no permitido se registra."""

    def __init__(
        self,
        *,
        url: str = _SEARCH_URL,
        title: str = _TITLE,
        content: str = "",
        contents: dict[str, str] | None = None,
        redirects: dict[str, str] | None = None,
        events: list[Event] | None = None,
        frame_urls: tuple[str, ...] = (),
    ) -> None:
        self.unknown_calls: list[str] = []
        self.url = url
        self.title_value = title
        self.content_value = content
        self._contents = contents or {}
        self._redirects = redirects or {}
        self.events = events if events is not None else []
        self.goto_calls: list[tuple[str, str | None]] = []
        self.wait_for_load_state_calls: list[str | None] = []
        self.wheel_calls: list[tuple[int, int]] = []
        self.mouse = MouseDouble(self)
        self.frames: list[FrameDouble] = [FrameDouble(frame) for frame in frame_urls]
        self.content_calls = 0
        self.title_calls = 0

    def goto(self, url: str, *, wait_until: str | None = None, **_: Any) -> None:
        self.goto_calls.append((url, wait_until))
        self.events.append(("goto", url))
        self.url = self._redirects.get(url, url)

    def wait_for_load_state(self, state: str | None = None, *_: Any, **__: Any) -> None:
        self.wait_for_load_state_calls.append(state)
        self.events.append(("wait_for_load_state", state))

    def title(self) -> str:
        self.title_calls += 1
        self.events.append(("title", self.title_value))
        return self.title_value

    def content(self) -> str:
        self.content_calls += 1
        self.events.append(("content", self.content_calls))
        return self._contents.get(self.url, self.content_value)

    def __getattr__(self, name: str) -> Callable[..., None]:
        def _record(*_: Any, **__: Any) -> None:
            self.unknown_calls.append(name)
            self.events.append(("unknown", name))

        return _record


class BrakeDouble:
    """Doble de `RunBrake`; registra `observe`; orden compartido con la página."""

    def __init__(
        self,
        *,
        events: list[Event] | None = None,
        risky: Callable[[str, str], bool] | None = None,
        error: BaseException | None = None,
    ) -> None:
        self.observe_calls: list[tuple[str, str]] = []
        self.frame_urls_calls: list[tuple[str, ...]] = []
        self.observed_contents: list[str] = []
        self.events = events if events is not None else []
        self._risky = risky
        self._error = error

    def observe(
        self,
        *,
        url: str,
        title: str,
        content: str = "",
        frame_urls: Iterable[str] = (),
    ) -> None:
        self.observe_calls.append((url, title))
        self.frame_urls_calls.append(tuple(frame_urls))
        self.observed_contents.append(content)
        self.events.append(("observe", url, title))
        if self._error is not None:
            raise self._error
        if self._risky is not None and self._risky(url, title):
            raise RiskDetectedError(RiskSignal.CAPTCHA)


class FakeSleeper:
    """`sleep` fake; registra duraciones; no duerme de verdad."""

    def __init__(self) -> None:
        self.durations: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.durations.append(seconds)


class FakeRunBlocker:
    def __init__(self, *, blocked: bool = False) -> None:
        self.is_blocked = blocked
        self.blocked_calls = 0
        self.block_calls: list[tuple[str, datetime]] = []

    def blocked(self) -> bool:
        self.blocked_calls += 1
        return self.is_blocked

    def block(self, *, signal: str, when: datetime) -> None:
        self.block_calls.append((signal, when))
        self.is_blocked = True


class FakeRunLogWriter:
    def __init__(self) -> None:
        self.entries: list[RunLogEntry] = []

    def write(self, entry: RunLogEntry) -> None:
        self.entries.append(entry)


class FakeClock:
    def __init__(self, moment: datetime = _NOW) -> None:
        self.moment = moment
        self.calls = 0

    def __call__(self) -> datetime:
        self.calls += 1
        return self.moment


def _real_brake(
    *, blocked: bool = False
) -> tuple[RunBrake, FakeRunBlocker, FakeRunLogWriter]:
    blocker = FakeRunBlocker(blocked=blocked)
    writer = FakeRunLogWriter()
    brake = build_run_brake(blocker, writer, clock=FakeClock())
    brake.start(limits=_limits())
    return brake, blocker, writer


def _search(
    page: PageDouble, *, sleeper: FakeSleeper, **kwargs: Any
) -> LinkedInJobSearch:
    params: dict[str, Any] = {
        "sleeper": sleeper,
        "scroll_steps": _SCROLL_STEPS,
        "scroll_pixels": _SCROLL_PIXELS,
    }
    params.update(kwargs)
    return LinkedInJobSearch(page, **params)


def _criteria_excluding(**terms: tuple[str, ...]) -> Criteria:
    """`_criteria()` con campos de `Exclusions` sustituidos para el test."""
    criteria = _criteria()
    exclusions = criteria.exclusions.model_copy(update=terms)
    return criteria.model_copy(update={"exclusions": exclusions})


def _card(linkedin_id: str, *, title: str, company: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title=title,
        company=company,
        modality=Modality.UNKNOWN,
        url=_view_url(linkedin_id),
    )


class DetailBlockingBrake(BrakeDouble):
    """Freno doble que bloquea solo al observar una página de detalle."""

    def __init__(self, *, message: str, events: list[Event] | None = None) -> None:
        super().__init__(events=events)
        self.message = message

    def observe(
        self,
        *,
        url: str,
        title: str,
        content: str = "",
        frame_urls: Iterable[str] = (),
    ) -> None:
        if "/jobs/view/" in url:
            raise RunBlockedError(self.message)
        super().observe(url=url, title=title, content=content, frame_urls=frame_urls)


class DetailFailingPage(PageDouble):
    """Página cuyo fallo técnico ocurre solo en el detalle: `goto` o `content`."""

    def __init__(self, *, failing: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.failing = failing

    def goto(self, url: str, *, wait_until: str | None = None, **_: Any) -> None:
        if self.failing == "goto" and "/jobs/view/" in url:
            raise TimeoutError("no se llegó a abrir la página de detalle")
        super().goto(url, wait_until=wait_until)

    def content(self) -> str:
        if self.failing == "content" and "/jobs/view/" in self.url:
            raise RuntimeError("falló la lectura del detalle")
        return super().content()


# Escenario 7: por cada búsqueda abrir y scroll (RF-08, RF-09, RF-10)


def test_collect_cards_goto_wait_and_scroll() -> None:
    page = PageDouble(content=_fixture("linkedin_jobs_page.html"), url=_SEARCH_URL)
    sleeper = FakeSleeper()
    brake = BrakeDouble()
    search = _search(page, sleeper=sleeper)

    offers = search.collect_cards(_SEARCH_URL, brake=brake)

    assert page.goto_calls == [(_SEARCH_URL, "domcontentloaded")]
    assert page.wait_for_load_state_calls == ["domcontentloaded", "domcontentloaded"]
    assert page.title_calls == 2
    # Freno antes y después del scroll; URL real tras navegar; título de página.
    assert brake.observe_calls == [(page.url, _TITLE), (page.url, _TITLE)]
    # Scroll con la rueda del ratón: eventos reales, sin JavaScript inyectado.
    assert page.wheel_calls == [(0, _SCROLL_PIXELS)] * _SCROLL_STEPS
    # `page.content()` para extraer; no se silencia nada.
    assert page.content_calls >= 1
    assert page.unknown_calls == []
    # Pausas humanas: startup + entre pasos + lectura; `sleep` fake.
    assert len(sleeper.durations) == _SCROLL_STEPS + 2
    # Tarjetas mínimas; sin CSS de LinkedIn; orden documento; sin repetidos.
    assert len(offers) == 3
    assert [offer.linkedin_id for offer in offers] == [
        "4100000001",
        "4100000002",
        "4100000003",
    ]
    assert all(offer.modality is Modality.UNKNOWN for offer in offers)
    assert offers[0].url == "https://www.linkedin.com/jobs/view/4100000001"
    assert all(offer.description is None for offer in offers)
    assert all(offer.salary is None for offer in offers)
    assert all(offer.seniority is None for offer in offers)
    assert all(offer.contract_type is None for offer in offers)
    assert all(offer.sector is None for offer in offers)


def test_collect_cards_goto_wait_before_scroll_and_observe_before_extract() -> None:
    events: list[Event] = []
    page = PageDouble(
        content=_fixture("linkedin_jobs_page_no_css.html"),
        url=_SEARCH_URL,
        events=events,
    )
    brake = BrakeDouble(events=events)
    _search(page, sleeper=FakeSleeper()).collect_cards(_SEARCH_URL, brake=brake)

    kinds = [event[0] for event in events]
    # `goto` + espera de carga antes de `observe`.
    assert kinds.index("goto") < kinds.index("wait_for_load_state")
    assert kinds.index("wait_for_load_state") < kinds.index("observe")
    # HTML leído antes del freno para detectar challenges en iframes.
    assert kinds.index("content") < kinds.index("observe")
    # Freno antes del scroll con la rueda.
    assert kinds.index("observe") < kinds.index("wheel")
    # `wait_until="domcontentloaded"`, no `networkidle`.
    assert page.wait_for_load_state_calls == [
        "domcontentloaded",
        "domcontentloaded",
    ]
    assert page.goto_calls[0][1] == "domcontentloaded"


# Escenario 8: scroll con `HumanPacer` determinista + `sleep` fake (RF-09)


def test_scroll_human_pacer_deterministic_fake_sleep() -> None:
    content = _fixture("linkedin_jobs_page.html")
    steps = _SCROLL_STEPS

    def _run(seed: int) -> tuple[list[float], PageDouble]:
        random.seed(seed)
        sleeper = FakeSleeper()
        page = PageDouble(content=content, url=_SEARCH_URL)
        _search(page, sleeper=sleeper, scroll_steps=steps).collect_cards(
            _SEARCH_URL, brake=BrakeDouble()
        )
        return sleeper.durations, page

    first, first_page = _run(_SEED)
    second, _ = _run(_SEED)

    # Misma semilla → mismo orden y duraciones; no se duerme de verdad.
    assert first == second
    assert len(first) == steps + 2  # startup + N entre pasos + lectura
    # Scroll en N pasos con la rueda; nada escrito en la página.
    assert first_page.wheel_calls == [(0, _SCROLL_PIXELS)] * steps
    assert first_page.unknown_calls == []

    # Duraciones de `startup_delay`/`between_steps_delay`/`reading_delay`, orden fijo.
    random.seed(_SEED)
    expected_startup = startup_delay()
    expected_between = [between_steps_delay() for _ in range(steps)]
    expected_reading = reading_delay(content)
    assert first == [expected_startup, *expected_between, expected_reading]
    assert first[0] == expected_startup
    assert first[1 : 1 + steps] == expected_between
    assert first[-1] == expected_reading


def test_scroll_steps_and_pixels_configurable_and_no_real_sleep() -> None:
    page = PageDouble(content="", url=_SEARCH_URL)
    sleeper = FakeSleeper()
    _search(page, sleeper=sleeper, scroll_steps=1, scroll_pixels=123).collect_cards(
        _SEARCH_URL, brake=BrakeDouble()
    )
    assert page.wheel_calls == [(0, 123)]
    assert len(sleeper.durations) == 3  # startup + 1 entre pasos + lectura


def test_sleep_default_is_infrastructure_sleep_and_injectable() -> None:
    assert callable(sleep)
    params = inspect.signature(LinkedInJobSearch.__init__).parameters
    assert params["sleeper"].default is sleep
    assert params["scroll_steps"].default == 3
    assert params["scroll_pixels"].default == 800
    assert params["wait_until"].default == "domcontentloaded"
    assert params["timeout_ms"].default == 20_000


# Escenario 14: página sin resultados (RF-14, CB-01, CB-22, CB-26)


def test_collect_cards_empty_page() -> None:
    page = PageDouble(content=_fixture("linkedin_jobs_empty.html"), url=_SEARCH_URL)
    result = _search(page, sleeper=FakeSleeper()).collect_cards(
        _SEARCH_URL, brake=BrakeDouble()
    )
    assert result == ()
    assert page.content_calls >= 1  # `page.content()` igualmente
    # Página sin scroll posible / contenido vacío → tupla vacía; no error.


def test_collect_cards_empty_string_content() -> None:
    page = PageDouble(content="", url=_SEARCH_URL)
    result = _search(page, sleeper=FakeSleeper()).collect_cards(
        _SEARCH_URL, brake=BrakeDouble()
    )
    assert result == ()


def test_collect_cards_reads_page_html_once() -> None:
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
    )
    page = PageDouble(content=_cards_html(cards), url=_SEARCH_URL)

    offers = _search(page, sleeper=FakeSleeper()).collect_cards(
        _SEARCH_URL, brake=BrakeDouble()
    )

    # El HTML se lee dos veces: la primera alimenta la pausa y la extracción; la
    # segunda, tras el desplazamiento, solo alimenta la detección del freno.
    assert page.content_calls == 2
    assert [offer.linkedin_id for offer in offers] == [
        "4100000001",
        "4100000002",
    ]


def test_collect_offers_empty_page_advances_no_offers() -> None:
    page = PageDouble(content=_fixture("linkedin_jobs_empty.html"), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(max_searches=1, max_offers_opened=10),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert offers == ()
    assert result.offers_opened == 0  # no `record_offer_opened`
    assert result.searches == 1  # `record_search` por página abierta
    assert result.profiles_visited == 0


# Escenario 15: `VolumeBudget` respetado (RF-15, RF-17, CB-14, CB-15)


def test_collect_offers_respects_volume_budget() -> None:
    urls = [
        "https://www.linkedin.com/jobs/search/?keywords=a",
        "https://www.linkedin.com/jobs/search/?keywords=b",
        "https://www.linkedin.com/jobs/search/?keywords=c",
    ]
    page = PageDouble(content=_many_cards_html(50), url=urls[0])
    search = _search(page, sleeper=FakeSleeper())
    budget = _budget(max_searches=2, max_offers_opened=5, max_profiles_visited=3)

    offers, result = search.collect_offers(
        urls,
        brake=BrakeDouble(),
        budget=budget,
        criteria=_criteria(),
        seen_ids=frozenset(),
    )

    # No más de `max_searches` páginas de búsqueda; `record_search` por página.
    assert [u for u, _ in page.goto_calls if "/jobs/search" in u] == urls[:2]
    assert result.searches == 2
    # Total ofertas ≤ `max_offers_opened`; `record_offer_opened` por apertura real.
    assert len(offers) == 5
    assert result.offers_opened == 5
    # Cada emitida corresponde a un `/jobs/view/` efectivamente abierto.
    assert len([u for u, _ in page.goto_calls if "/jobs/view/" in u]) == 5
    # `record_profile_visited` no se llama.
    assert result.profiles_visited == 0
    # `search_limit_reached`/`offer_limit_reached` paran; sin exceder.
    assert result.search_limit_reached()
    assert result.offer_limit_reached()
    assert not result.profile_limit_reached()
    # `deduplicate_offers`; orden documento.
    assert len({offer.linkedin_id for offer in offers}) == len(offers)


def test_collect_offers_deduplicates_across_pages() -> None:
    html = '<ul><li><a href="/jobs/view/77">X</a><span>C</span></li></ul>'
    page = PageDouble(content=html, url="u1")
    offers, _ = _search(page, sleeper=FakeSleeper()).collect_offers(
        ["u1", "u2"],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert len(offers) == 1
    assert offers[0].linkedin_id == "77"


def test_collect_offers_max_offers_zero_emits_nothing() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(max_offers_opened=0),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert offers == ()
    assert result.offers_opened == 0
    # No error; página de búsqueda abierta pero ningún detalle abierto.
    assert result.searches == 1
    assert all("/jobs/view/" not in u for u, _ in page.goto_calls)


def test_collect_offers_max_searches_zero_opens_nothing() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL, _SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(max_searches=0),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert offers == ()
    assert page.goto_calls == []  # no se abre nada
    assert result.searches == 0
    assert result.offers_opened == 0


def test_collect_offers_offers_opened_capped_below_card_count() -> None:
    page = PageDouble(content=_many_cards_html(10), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(max_offers_opened=3),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert len(offers) == 3
    assert result.offers_opened == 3
    assert result.offer_limit_reached()


def test_collect_offers_search_limit_reached_at_start() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    already = _budget(searches=3, max_searches=3)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=already,
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert offers == ()
    assert page.goto_calls == []  # `search_limit_reached` al empezar (3 alcanzado)
    assert result.searches == 3


# Escenario 16: límites duros 3/30/3 (RF-16, RF-18, CB-13, CB-17, CB-18)


def test_collect_offers_hard_limits_3_30_3() -> None:
    urls = [f"https://www.linkedin.com/jobs/search/?keywords={i}" for i in range(20)]
    page = PageDouble(content=_many_cards_html(100), url=urls[0])
    # `VolumeBudget` construido a mano con máximos por encima de los duros.
    hand_built = _budget(
        max_searches=999, max_offers_opened=999, max_profiles_visited=999
    )

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        urls,
        brake=BrakeDouble(),
        budget=hand_built,
        criteria=_criteria(),
        seen_ids=frozenset(),
    )

    search_gotos = [u for u, _ in page.goto_calls if "/jobs/search" in u]
    detail_gotos = [u for u, _ in page.goto_calls if "/jobs/view/" in u]
    assert len(search_gotos) == HARD_MAX_SEARCHES == 3
    assert result.searches == 3
    assert len(offers) == HARD_MAX_OFFERS_OPENED == 30
    assert len(detail_gotos) == HARD_MAX_OFFERS_OPENED == 30
    assert result.offers_opened == 30
    assert result.max_searches == 3
    assert result.max_offers_opened == 30
    assert result.max_profiles_visited == HARD_MAX_PROFILES_VISITED == 3
    assert result.profiles_visited == 0  # no se visitan perfiles
    assert not result.profile_limit_reached()  # 0 < 3; no se toca el máximo
    # `fit_threshold` no transportado.
    assert not hasattr(result, "fit_threshold")


def test_collect_offers_negative_limits_clamped_to_zero() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    negative = _budget(max_searches=-5, max_offers_opened=-5, max_profiles_visited=-5)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=negative,
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert offers == ()
    assert page.goto_calls == []
    assert result.max_searches == 0
    assert result.max_offers_opened == 0
    assert result.max_profiles_visited == 0


def test_collect_offers_reclamps_hand_built_budget() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(max_offers_opened=10_000, max_searches=10_000),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert result.max_offers_opened == 30
    assert result.max_searches == 3
    assert len(offers) == 5


def test_collect_offers_uses_volume_budget_and_hard_constants() -> None:
    budget = volume_budget(
        _limits(max_searches=100, max_offers_opened=100, max_profiles_visited=100)
    )
    assert budget.max_searches == HARD_MAX_SEARCHES == 3
    assert budget.max_offers_opened == HARD_MAX_OFFERS_OPENED == 30
    assert budget.max_profiles_visited == HARD_MAX_PROFILES_VISITED == 3
    assert not hasattr(budget, "fit_threshold")  # `fit_threshold` no transportado


# Escenario 18: freno `CAPTCHA` (RF-19, RF-20, CB-19, CB-20)


def test_brake_captcha_stops() -> None:
    checkpoint = "https://www.linkedin.com/checkpoint/challenge"
    page = PageDouble(
        content=_fixture("linkedin_jobs_page.html"), url=checkpoint, title="LinkedIn"
    )
    sleeper = FakeSleeper()
    brake, blocker, writer = _real_brake()

    with pytest.raises(RiskDetectedError) as exc_info:
        _search(page, sleeper=sleeper).collect_cards(checkpoint, brake=brake)

    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert detect_risk(url=checkpoint, title="LinkedIn") is RiskSignal.CAPTCHA
    # Bloqueo persistente + log `stopped_by_risk` con la señal; no se sigue.
    assert blocker.block_calls == [(RiskSignal.CAPTCHA.value, _NOW)]
    assert blocker.is_blocked
    assert len(writer.entries) == 1
    assert writer.entries[0].result == "stopped_by_risk"
    assert writer.entries[0].signal is RiskSignal.CAPTCHA
    assert page.wheel_calls == []  # no scroll tras el freno
    assert sleeper.durations == []  # no `startup_delay` tras el freno
    assert page.content_calls == 1  # HTML leído para detectar la señal
    assert checkpoint not in str(exc_info.value)  # sin datos sensibles


@pytest.mark.parametrize("marker", ["/checkpoint", "captcha", "checkpoint"])
def test_brake_captcha_stops_markers(marker: str) -> None:
    if marker.startswith("/"):
        url = f"https://www.linkedin.com{marker}/challenge"
        title = "LinkedIn"
    else:
        url = "https://www.linkedin.com/jobs/search/"
        title = marker
    page = PageDouble(content="", url=url, title=title)
    brake, blocker, _ = _real_brake()
    with pytest.raises(RiskDetectedError) as exc_info:
        _search(page, sleeper=FakeSleeper()).collect_cards(url, brake=brake)
    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert blocker.is_blocked


# Escenario 19: freno actividad inusual (RF-20)


@pytest.mark.parametrize(
    "title", ["Unusual activity", "restricted", "Suspicious activity"]
)
def test_brake_unusual_activity_stops(title: str) -> None:
    url = "https://www.linkedin.com/jobs/search/"
    page = PageDouble(content="", url=url, title=title)
    sleeper = FakeSleeper()
    brake, blocker, writer = _real_brake()

    with pytest.raises(RiskDetectedError) as exc_info:
        _search(page, sleeper=sleeper).collect_cards(url, brake=brake)

    assert exc_info.value.signal is RiskSignal.UNUSUAL_ACTIVITY
    assert blocker.block_calls == [(RiskSignal.UNUSUAL_ACTIVITY.value, _NOW)]
    assert writer.entries[0].result == "stopped_by_risk"
    assert writer.entries[0].signal is RiskSignal.UNUSUAL_ACTIVITY
    assert page.wheel_calls == []
    assert sleeper.durations == []
    assert page.content_calls == 1


# Escenario 20: freno sesión cerrada (RF-20)


@pytest.mark.parametrize(
    ("url", "title"),
    [
        ("https://www.linkedin.com/login", "LinkedIn"),
        ("https://www.linkedin.com/authwall", "LinkedIn"),
        ("https://www.linkedin.com/jobs/search/", "Sign in"),
        ("https://www.linkedin.com/jobs/search/", "Inicia sesión"),
    ],
)
def test_brake_session_closed_stops(url: str, title: str) -> None:
    page = PageDouble(content="", url=url, title=title)
    sleeper = FakeSleeper()
    brake, blocker, writer = _real_brake()

    with pytest.raises(RiskDetectedError) as exc_info:
        _search(page, sleeper=sleeper).collect_cards(url, brake=brake)

    assert exc_info.value.signal is RiskSignal.SESSION_CLOSED
    assert blocker.block_calls == [(RiskSignal.SESSION_CLOSED.value, _NOW)]
    assert writer.entries[0].result == "stopped_by_risk"
    assert writer.entries[0].signal is RiskSignal.SESSION_CLOSED
    assert page.wheel_calls == []
    assert sleeper.durations == []
    assert page.content_calls == 1


# Escenario 21: freno en cada página (RF-19, RF-20, CB-19, CB-20)


def test_brake_observe_called_every_page() -> None:
    events: list[Event] = []
    urls = [
        "https://www.linkedin.com/jobs/search/?keywords=a",
        "https://www.linkedin.com/jobs/search/?keywords=b",
        "https://www.linkedin.com/jobs/search/?keywords=c",
    ]
    page = PageDouble(
        content=_many_cards_html(2), url=urls[0], title=_TITLE, events=events
    )
    brake = BrakeDouble(events=events)
    search = _search(page, sleeper=FakeSleeper())

    offers, _ = search.collect_offers(
        urls,
        brake=brake,
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )

    kinds = [event[0] for event in events]
    observes = [event for event in events if event[0] == "observe"]
    detail_urls = [offer.url for offer in offers]
    # Dos `observe` por página abierta: tras la carga y tras el desplazamiento,
    # en cada búsqueda y en cada detalle; sin señal se continúa.
    expected_pages = [*urls, *detail_urls]
    assert len(observes) == 2 * len(expected_pages) == kinds.count("observe")
    assert [event[1] for event in observes] == [
        url for url in expected_pages for _ in range(2)
    ]
    assert [event[2] for event in observes] == [_TITLE] * len(observes)
    assert offers
    # `observe` antes de scroll/extracción en cada página.
    assert kinds.index("content") < kinds.index("observe")
    assert kinds.index("observe") < kinds.index("wheel")
    # `collect_offers` observa cada búsqueda de `collect_cards` y cada apertura.
    assert len(brake.observe_calls) == len(observes)

    # Por página: `goto`/carga → `content` → `observe` → `wheel`.
    pages: list[list[Event]] = []
    current: list[Event] | None = None
    for event in events:
        if event[0] == "goto":
            current = []
            pages.append(current)
        if current is not None:
            current.append(event)
    for page_events in pages:
        page_kinds = [event[0] for event in page_events]
        if "observe" in page_kinds:
            observed = page_kinds.index("observe")
            if "content" in page_kinds:
                assert page_kinds.index("content") < observed
            if "wheel" in page_kinds:
                assert observed < page_kinds.index("wheel")


def test_brake_signal_on_any_page_stops_all() -> None:
    urls = [
        "https://www.linkedin.com/jobs/search/?keywords=a",
        "https://www.linkedin.com/checkpoint/challenge",
        "https://www.linkedin.com/jobs/search/?keywords=c",
    ]
    page = PageDouble(content=_many_cards_html(2), url=urls[0], title=_TITLE)
    brake, blocker, _ = _real_brake()

    with pytest.raises(RiskDetectedError):
        _search(page, sleeper=FakeSleeper()).collect_offers(
            urls,
            brake=brake,
            budget=_budget(),
            criteria=_criteria(),
            seen_ids=frozenset(),
        )

    # Se para todo; no se sigue navegando; página tras la señal no se abre.
    assert len(page.goto_calls) == 2
    assert [u for u, _ in page.goto_calls] == urls[:2]
    assert blocker.is_blocked


def test_run_blocked_error_propagates() -> None:
    page = PageDouble(content="", url=_SEARCH_URL)
    brake = BrakeDouble(error=RunBlockedError("bloqueado"))
    with pytest.raises(RunBlockedError):
        _search(page, sleeper=FakeSleeper()).collect_cards(_SEARCH_URL, brake=brake)
    assert page.wheel_calls == []
    assert page.content_calls == 1


def test_run_blocked_error_when_prior_block() -> None:
    blocker = FakeRunBlocker(blocked=True)
    writer = FakeRunLogWriter()
    brake = build_run_brake(blocker, writer, clock=FakeClock())
    page = PageDouble(content="", url=_SEARCH_URL)

    with pytest.raises(RunBlockedError):
        brake.start(limits=_limits())  # `RunBlockedError` al empezar; bloqueo previo

    # No se abre nada; no se añade bloqueo nuevo; no se escribe registro.
    assert page.goto_calls == []
    assert blocker.block_calls == []
    assert writer.entries == []


def test_risk_detected_error_not_silenced() -> None:
    page = PageDouble(content="", url=_SEARCH_URL, title="captcha")
    brake, _, _ = _real_brake()
    with pytest.raises(RiskDetectedError):
        _search(page, sleeper=FakeSleeper()).collect_cards(_SEARCH_URL, brake=brake)


# CB-21: error de Playwright no se silencia; no se emite tarjeta


def test_playwright_error_not_silenced() -> None:
    class BrokenMouse(MouseDouble):
        def wheel(self, delta_x: int, delta_y: int) -> None:
            if self.where == "wheel":
                raise RuntimeError("wheel falló")
            super().wheel(delta_x, delta_y)

    class BrokenPage(PageDouble):
        def __init__(self, where: str) -> None:
            super().__init__(content="", url=_SEARCH_URL)
            self.where = where
            broken_mouse = BrokenMouse(self)
            broken_mouse.where = where
            self.mouse = broken_mouse

        def goto(self, url: str, *, wait_until: str | None = None, **_: Any) -> None:
            if self.where == "goto":
                raise RuntimeError("goto falló")
            super().goto(url, wait_until=wait_until)

        def wait_for_load_state(
            self, state: str | None = None, *_: Any, **__: Any
        ) -> None:
            if self.where == "wait_for_load_state":
                raise RuntimeError("wait falló")
            super().wait_for_load_state(state)

        def title(self) -> str:
            if self.where == "title":
                raise RuntimeError("title falló")
            return super().title()

        def content(self) -> str:
            if self.where == "content":
                raise RuntimeError("content falló")
            return super().content()

    for where in ("goto", "wait_for_load_state", "title", "wheel", "content"):
        page = BrokenPage(where)
        with pytest.raises(RuntimeError):
            _search(page, sleeper=FakeSleeper()).collect_cards(
                _SEARCH_URL, brake=BrakeDouble()
            )


# Escenario 22: sin acciones / solo lectura (RF-08, RF-22, RF-24, RF-25)


def test_read_only_no_input_no_click_no_login() -> None:
    events: list[Event] = []
    page = PageDouble(
        content=_fixture("linkedin_jobs_page.html"), url=_SEARCH_URL, events=events
    )
    brake = BrakeDouble(events=events)
    search = _search(page, sleeper=FakeSleeper(), scroll_steps=2)

    offers, result = search.collect_offers(
        [_SEARCH_URL],
        brake=brake,
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )

    # Nada escrito; ninguna acción; sin login; sin perfiles.
    assert page.unknown_calls == []
    assert not _FORBIDDEN_PAGE_CALLS.intersection(page.unknown_calls)
    used_kinds = {event[0] for event in events}
    assert not _FORBIDDEN_PAGE_CALLS.intersection(used_kinds)
    assert used_kinds <= {
        "goto",
        "wait_for_load_state",
        "observe",
        "title",
        "wheel",
        "content",
    }
    # El scroll usa la rueda: eventos reales, sin JavaScript inyectado.
    assert all((dx, dy) == (0, _SCROLL_PIXELS) for dx, dy in page.wheel_calls)
    # `goto` a la búsqueda construida y, de solo lectura, al detalle de las
    # ofertas emitidas; no login; no perfiles.
    search_gotos = [u for u, _ in page.goto_calls if "/jobs/view/" not in u]
    detail_gotos = [u for u, _ in page.goto_calls if "/jobs/view/" in u]
    assert search_gotos == [_SEARCH_URL]
    assert detail_gotos == [offer.url for offer in offers]
    assert all("/login" not in u and "/authwall" not in u for u, _ in page.goto_calls)
    assert all("/in/" not in u for u, _ in page.goto_calls)
    # No `record_profile_visited`; solo búsquedas y `/jobs/view/`.
    assert result.profiles_visited == 0
    assert offers
    assert all(wait == "domcontentloaded" for _, wait in page.goto_calls)


# Escenario 23: integración `ChromeSession`/`BrowserSession` (RF-21, RNF-02, RNF-03)


def test_integration_chrome_session(tmp_path: Path) -> None:
    session = ChromeSession(
        profile_dir=tmp_path / "chrome-profile",
        port_file=tmp_path / "data" / "chrome-port",
    )
    # `BrowserSession` (protocolo de sesión) no cambia; `ChromeSession` sigue.
    assert isinstance(session, BrowserSession)
    members = {
        name
        for name, member in vars(BrowserSession).items()
        if callable(member) and not name.startswith("_")
    }
    assert members == {"start", "connect", "first_login", "close"}
    assert not hasattr(BrowserSession, "connect_over_cdp")
    assert callable(session.start) and callable(session.connect)
    assert callable(session.first_login) and callable(session.close)
    # `LocalPortLease` intacto; `sleep` intacto; Playwright solo en `browser/`.
    assert LocalPortLease is not None
    assert callable(sleep)

    # `Criteria`/`storage` intactos; `Limits.fit_threshold` sigue; `Modality`.
    criteria = _criteria()
    assert criteria.limits.fit_threshold == 70
    assert criteria.limits.max_searches == 3
    assert criteria.limits.max_offers_opened == 30
    assert criteria.limits.max_profiles_visited == 3
    assert Modality.REMOTE.value == "remote"

    # `detect_risk`, `RunBrake`, `RunBlocker`, `RunLogWriter`, `VolumeBudget`,
    # `HumanPacer`/`pacer`, `sleep`, `deduplicate_offers`, `JobOffer` intactos.
    assert detect_risk(url="https://www.linkedin.com/jobs/search/", title="") is None
    assert callable(startup_delay) and callable(between_steps_delay)
    assert callable(reading_delay)
    assert isinstance(_budget(), VolumeBudget)
    assert JobOffer is not None

    # El adaptador obtiene una página (`Any`) y funciona con `RunBrake`.
    page = PageDouble(content=_fixture("linkedin_jobs_page.html"), url=_SEARCH_URL)
    sleeper = FakeSleeper()
    brake, _, _ = _real_brake()
    offers, _ = LinkedInJobSearch(page, sleeper=sleeper).collect_offers(
        [_SEARCH_URL],
        brake=brake,
        budget=volume_budget(criteria.limits),
        criteria=criteria,
        seen_ids=frozenset(),
    )
    assert offers
    assert deduplicate_offers(offers, set()) == offers
    assert sleeper.durations


# Escenario 24: datos personales y seguridad (RF-23..26, CB-24)


def test_no_personal_data_persisted_no_secrets_no_query_in_log() -> None:
    url = (
        "https://www.linkedin.com/jobs/search/"
        "?keywords=backend&location=Madrid&f_TPR=r86400#results"
    )
    page = PageDouble(
        content=_fixture("linkedin_jobs_page.html"), url=url, title=_TITLE
    )
    brake, blocker, _ = _real_brake()
    search = _search(page, sleeper=FakeSleeper())

    offers, budget = search.collect_offers(
        [url],
        brake=brake,
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )

    # Solo campos mínimos; sin datos personales; sin inventar. El detalle del
    # fixture no trae encabezado «Descripción» ni equipo de contratación.
    for offer in offers:
        assert offer.modality is Modality.UNKNOWN
        assert offer.description is None
        assert offer.hiring_contact is None
        assert offer.salary is None
        assert offer.seniority is None
        assert offer.contract_type is None
        assert offer.sector is None
        assert offer.url == f"https://www.linkedin.com/jobs/view/{offer.linkedin_id}"

    # `VolumeBudget` no transporta `fit_threshold`; no se persiste oferta raspada.
    assert not hasattr(budget, "fit_threshold")
    assert budget.profiles_visited == 0
    assert blocker.block_calls == []  # sin señal, sin bloqueo

    # URL registrada sin consulta ni fragmento; sin clave ni secreto.
    # `RunBrake` no escribe sin `finish`; comprobamos saneado con `observe`.
    writer = FakeRunLogWriter()
    blocker2 = FakeRunBlocker()
    brake2 = build_run_brake(blocker2, writer, clock=FakeClock())
    brake2.start(limits=_limits())
    brake2.observe(url=url, title=_TITLE)
    brake2.finish(result="completed")
    pages = writer.entries[0].pages
    assert len(pages) == 1
    recorded = pages[0].url
    assert recorded == "https://www.linkedin.com/jobs/search/"
    assert "?" not in recorded and "#" not in recorded
    assert "keywords" not in recorded and "location" not in recorded
    assert "f_TPR" not in recorded
    assert "li_at" not in recorded and ".env" not in recorded
    # `keywords`/`location` construidas no se persisten; nada a servicios externos.
    # No `Output`, no `seen.json`, no `storage` nuevo; `record_profile_visited` no.
    assert not hasattr(brake2, "send") and not hasattr(brake2, "publish")
    assert not hasattr(budget, "fit_threshold")


# TASK-07: abrir ofertas — escenarios 1, 2, 5, 6, 7, 9 y CB-02 a CB-05
# (fixtures nuevos `linkedin_job_detail*.html`, dobles de página, `sleeper`
# inyectado; sin red ni LinkedIn real, RNF-03).


def test_open_offer_enriches_card_from_detail_fixture() -> None:
    card = _card(
        "4100000001", title="Ingeniero/a de datos", company="Fábrica Ficticia S.L."
    )
    page = PageDouble(
        url=_SEARCH_URL,
        contents={card.url: _fixture("linkedin_job_detail.html")},
    )
    sleeper = FakeSleeper()
    brake = BrakeDouble()

    offer = _search(page, sleeper=sleeper).open_offer(card, brake=brake)

    # Solo lectura: navegar la URL de la tarjeta, esperar carga, freno, pausa de
    # lectura, un desplazamiento con la rueda, espera y segundo freno; sin
    # escritura.
    assert page.goto_calls == [(card.url, "domcontentloaded")]
    assert page.wait_for_load_state_calls == ["domcontentloaded", "domcontentloaded"]
    assert brake.observe_calls == [(card.url, _TITLE), (card.url, _TITLE)]
    assert page.wheel_calls == [(0, _SCROLL_PIXELS)]
    assert page.unknown_calls == []
    assert page.content_calls == 2
    assert len(sleeper.durations) == 1
    assert sleeper.durations[0] >= 0.5

    # Conserva los campos de la tarjeta; añade descripción y contacto.
    assert offer is not card
    assert offer.linkedin_id == card.linkedin_id
    assert offer.title == card.title
    assert offer.company == card.company
    assert offer.location == card.location
    assert offer.modality is card.modality
    assert offer.url == card.url
    assert offer.description == _DETAIL_DESCRIPTION
    assert offer.hiring_contact == _DETAIL_CONTACT

    # Solo los dos textos: sin HTML, sin secciones vecinas, sin otros campos.
    assert "<" not in offer.description
    assert "<" not in offer.hiring_contact
    assert "Formación anual" not in offer.description
    assert "Acerca de la empresa" not in offer.description
    assert "hace productos" not in offer.hiring_contact
    assert "Ingeniero/a de datos" not in offer.description


def test_open_offer_without_team_block_leaves_hiring_contact_none() -> None:
    card = _card(
        "4100000002", title="Analista de datos", company="Productos Inventados S.A."
    )
    page = PageDouble(
        url=_SEARCH_URL,
        contents={card.url: _fixture("linkedin_job_detail_no_team.html")},
    )

    offer = _search(page, sleeper=FakeSleeper()).open_offer(card, brake=BrakeDouble())

    assert offer.description == _NO_TEAM_DESCRIPTION
    assert offer.hiring_contact is None


# RF-06: `open_offer` copia señales y tamaño del detalle a la oferta. HTML
# ficticio en línea; los textos de señal fuera de «Descripción» y de contacto.

_DETAIL_WITH_SIGNALS = """<main>
  <section class="topcard">
    <h1>Ingeniero backend</h1>
    <p>Empresa Ficticia S.L. · Sevilla, España</p>
    <p>Empresa verificada</p>
    <p>Fundada en 2015 · 51–200 empleados</p>
  </section>
  <h2>Descripción</h2>
  <p>Desarrollar APIs en Python. Empresa verificada con 900 empleados.</p>
  <h2>Acerca de la empresa</h2>
  <p>Republicada hace dos semanas.</p>
</main>"""

_DETAIL_WITHOUT_SIGNALS = """<main>
  <h2>Descripción</h2>
  <p>Desarrollar APIs en Python.</p>
  <h2>Requisitos</h2>
  <p>Tres años de experiencia.</p>
</main>"""


def test_open_offer_copies_trust_signals_and_size_from_detail() -> None:
    card = _card("4100000021", title="Ingeniero backend", company="Empresa Ficticia")
    page = PageDouble(url=_SEARCH_URL, contents={card.url: _DETAIL_WITH_SIGNALS})

    offer = _search(page, sleeper=FakeSleeper()).open_offer(card, brake=BrakeDouble())

    assert offer.company_trust_signals == (
        "verified_page",
        "employee_count",
        "company_age",
        "repost",
    )
    assert offer.company_size == (51, 200)
    # Los campos de tarjeta y la descripción se conservan junto a los nuevos.
    assert offer.linkedin_id == card.linkedin_id
    assert offer.title == card.title
    assert offer.description == (
        "Desarrollar APIs en Python. Empresa verificada con 900 empleados."
    )
    assert offer.hiring_contact is None
    # La tarjeta de entrada no se modifica.
    assert card.company_trust_signals == ()
    assert card.company_size is None


def test_open_offer_without_signals_or_size_gives_empty_list_and_none() -> None:
    # CB-09 en el adaptador: sin señales ni tamaño en el detalle, no es error.
    card = _card("4100000022", title="Analista", company="Empresa Ficticia")
    page = PageDouble(url=_SEARCH_URL, contents={card.url: _DETAIL_WITHOUT_SIGNALS})

    offer = _search(page, sleeper=FakeSleeper()).open_offer(card, brake=BrakeDouble())

    assert offer.company_trust_signals == ()
    assert offer.company_size is None
    assert offer.description == "Desarrollar APIs en Python."


def test_card_excluded_before_open_never_navigates() -> None:
    # Escenario 1: excluida por título con los datos de la tarjeta.
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
        ("4100000003", "Analista 3 prácticas", "Datos Tres"),
    )
    events: list[Event] = []
    page = PageDouble(content=_cards_html(cards), url=_SEARCH_URL, events=events)
    brake = BrakeDouble(events=events)
    budget = _budget()

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=brake,
        budget=budget,
        criteria=_criteria_excluding(title_words=("prácticas",)),
        seen_ids=frozenset(),
    )

    detail_gotos = [u for u, _ in page.goto_calls if "/jobs/view/" in u]
    assert detail_gotos == [_view_url("4100000001"), _view_url("4100000002")]
    assert _view_url("4100000003") not in detail_gotos
    assert [offer.linkedin_id for offer in offers] == ["4100000001", "4100000002"]
    # La excluida antes de abrir no avanza la cuenta de ofertas abiertas.
    assert result.offers_opened == 2
    assert budget.offers_opened == 0  # el presupuesto de entrada no se muta
    kinds = [event[0] for event in events]
    assert kinds.count("goto") == 3  # una búsqueda y dos detalles


def test_seen_id_never_opens() -> None:
    # Escenario 2: el ID visto por parámetro no se abre ni se devuelve.
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
    )
    page = PageDouble(content=_cards_html(cards), url=_SEARCH_URL)

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=frozenset({"4100000002"}),
    )

    detail_gotos = [u for u, _ in page.goto_calls if "/jobs/view/" in u]
    assert detail_gotos == [_view_url("4100000001")]
    assert [offer.linkedin_id for offer in offers] == ["4100000001"]
    assert result.offers_opened == 1

    # CB-02: vistos vacío → todas las que superan el primer filtro se abren.
    empty_seen_page = PageDouble(content=_cards_html(cards), url=_SEARCH_URL)
    offers_all, result_all = _search(
        empty_seen_page, sleeper=FakeSleeper()
    ).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert [offer.linkedin_id for offer in offers_all] == ["4100000001", "4100000002"]
    assert [u for u, _ in empty_seen_page.goto_calls if "/jobs/view/" in u] == [
        _view_url("4100000001"),
        _view_url("4100000002"),
    ]
    assert result_all.offers_opened == 2


def test_offer_discarded_by_description_still_consumes_open() -> None:
    # Escenario 5: supera el primer filtro; la descripción del detalle la
    # descarta; la apertura queda consumida.
    cards = (("4100000001", "Analista 1", "Datos Uno"),)
    page = PageDouble(
        content=_cards_html(cards),
        url=_SEARCH_URL,
        contents={_view_url("4100000001"): _fixture("linkedin_job_detail.html")},
    )

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria_excluding(description_words=("presencial",)),
        seen_ids=frozenset(),
    )

    assert offers == ()
    assert result.offers_opened == 1
    assert [u for u, _ in page.goto_calls if "/jobs/view/" in u] == [
        _view_url("4100000001")
    ]


def test_offer_limit_reached_stops_opening() -> None:
    # Escenario 6: cuenta ya igual al máximo → no abre ningún detalle más.
    cards = tuple((f"410000000{i}", f"Analista {i}", f"Datos {i}") for i in (1, 2, 3))
    page = PageDouble(content=_cards_html(cards), url=_SEARCH_URL)
    reached = _budget(offers_opened=2, max_offers_opened=2)

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=reached,
        criteria=_criteria(),
        seen_ids=frozenset(),
    )

    assert offers == ()
    assert [u for u, _ in page.goto_calls if "/jobs/view/" in u] == []
    assert result.offers_opened == 2
    assert result.offer_limit_reached()
    assert result.searches == 1  # la búsqueda sí se hizo

    # Con una apertura disponible: abre una y para al llegar al tope (CB-03
    # con máximo cero lo cubre `test_collect_offers_max_offers_zero_emits_nothing`).
    page_next = PageDouble(content=_cards_html(cards), url=_SEARCH_URL)
    almost = _budget(offers_opened=2, max_offers_opened=3)
    offers_next, result_next = _search(page_next, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=almost,
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    assert [u for u, _ in page_next.goto_calls if "/jobs/view/" in u] == [
        offers_next[0].url
    ]
    assert len(offers_next) == 1
    assert result_next.offers_opened == 3


def test_risk_and_blocked_errors_propagate_on_detail_open() -> None:
    # Escenario 7, caso señal: la página de detalle dispara el freno.
    checkpoint = "https://www.linkedin.com/checkpoint/challenge"
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
    )
    events: list[Event] = []
    page = PageDouble(
        content=_cards_html(cards),
        url=_SEARCH_URL,
        redirects={_view_url("4100000002"): checkpoint},
        events=events,
    )
    brake, blocker, writer = _real_brake()
    budget = _budget()

    with pytest.raises(RiskDetectedError) as exc_info:
        _search(page, sleeper=FakeSleeper()).collect_offers(
            [_SEARCH_URL],
            brake=brake,
            budget=budget,
            criteria=_criteria(),
            seen_ids=frozenset(),
        )

    # Se propaga con su forma actual: señal y mensaje, sin contenido añadido.
    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert str(exc_info.value) == str(RiskDetectedError(RiskSignal.CAPTCHA))
    assert "/jobs/view/" not in str(exc_info.value)
    assert blocker.is_blocked
    assert writer.entries[0].result == "stopped_by_risk"
    assert [u for u, _ in page.goto_calls if "/jobs/view/" in u] == [
        _view_url("4100000001"),
        _view_url("4100000002"),
    ]
    # El HTML se leyó para detectar la señal, pero tras el freno no se desplaza
    # ni se vuelve a leer para extraer el detalle.
    last_goto = max(index for index, event in enumerate(events) if event[0] == "goto")
    after = [event[0] for event in events[last_goto + 1 :]]
    assert "wheel" not in after
    assert after.count("content") == 1
    assert budget.offers_opened == 0  # el de entrada no se muta

    # Escenario 7, caso bloqueo previo: `RunBlockedError` al intentar abrir.
    pre_blocked = FakeRunBlocker(blocked=True)
    prior = build_run_brake(pre_blocked, FakeRunLogWriter(), clock=FakeClock())
    with pytest.raises(RunBlockedError) as start_exc:
        prior.start(limits=_limits())
    message = str(start_exc.value)

    page_blocked = PageDouble(content=_cards_html(cards[:1]), url=_SEARCH_URL)
    budget_blocked = _budget()
    with pytest.raises(RunBlockedError) as blocked:
        _search(page_blocked, sleeper=FakeSleeper()).collect_offers(
            [_SEARCH_URL],
            brake=DetailBlockingBrake(message=message),
            budget=budget_blocked,
            criteria=_criteria(),
            seen_ids=frozenset(),
        )

    assert str(blocked.value) == message  # sin silenciar ni cambiar su forma
    assert [u for u, _ in page_blocked.goto_calls if "/jobs/view/" in u] == [
        _view_url("4100000001")
    ]
    # Dos para la búsqueda (carga y tras el desplazamiento) y uno para detectar
    # la señal en el detalle bloqueado.
    assert page_blocked.content_calls == 3
    assert budget_blocked.offers_opened == 0


def test_offers_opened_counts_pages_actually_opened() -> None:
    # Escenario 9: vistas, excluidas antes de abrir, descartadas tras abrir;
    # `offers_opened` igual al número de `/jobs/view/` efectivamente abiertos.
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
        ("4100000003", "Analista 3 prácticas", "Datos Tres"),
        ("4100000004", "Analista 4", "Datos Cuatro"),
    )
    detail = _fixture("linkedin_job_detail.html")
    page = PageDouble(
        content=_cards_html(cards),
        url=_SEARCH_URL,
        contents={
            _view_url("4100000001"): _fixture("linkedin_job_detail_no_team.html"),
            _view_url("4100000004"): detail,
        },
    )

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria_excluding(
            title_words=("prácticas",), description_words=("presencial",)
        ),
        seen_ids=frozenset({"4100000002"}),
    )

    detail_gotos = [u for u, _ in page.goto_calls if "/jobs/view/" in u]
    assert detail_gotos == [_view_url("4100000001"), _view_url("4100000004")]
    assert result.offers_opened == len(detail_gotos) == 2
    # Solo una emitida: la otra fue abierta y descartada por descripción.
    assert [offer.linkedin_id for offer in offers] == ["4100000001"]
    assert offers[0].description == _NO_TEAM_DESCRIPTION
    assert offers[0].hiring_contact is None


@pytest.mark.parametrize(
    ("failing", "error"),
    [("goto", TimeoutError), ("content", RuntimeError)],
)
def test_navigation_failure_propagates_without_counting(
    failing: str, error: type[Exception]
) -> None:
    # CB-04: error técnico en la apertura del detalle; no se silencia y la
    # apertura no consumida no cuenta.
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
    )
    page = DetailFailingPage(
        failing=failing, content=_cards_html(cards), url=_SEARCH_URL
    )
    budget = _budget()

    with pytest.raises(error):
        _search(page, sleeper=FakeSleeper()).collect_offers(
            [_SEARCH_URL],
            brake=BrakeDouble(),
            budget=budget,
            criteria=_criteria(),
            seen_ids=frozenset(),
        )

    detail_gotos = [u for u, _ in page.goto_calls if "/jobs/view/" in u]
    assert len(detail_gotos) <= 1  # la segunda tarjeta no se intenta
    assert budget.offers_opened == 0


def test_seen_ids_not_mutated() -> None:
    # CB-05: el conjunto recibido por el paso no se modifica al abrir.
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
    )
    seen = frozenset({"4100000002"})

    offers, _ = _search(
        PageDouble(content=_cards_html(cards), url=_SEARCH_URL), sleeper=FakeSleeper()
    ).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=seen,
    )

    assert seen == frozenset({"4100000002"})
    assert [offer.linkedin_id for offer in offers] == ["4100000001"]

    # Reutilizar el mismo conjunto da el mismo resultado: no se consume.
    page_again = PageDouble(content=_cards_html(cards), url=_SEARCH_URL)
    offers_again, _ = _search(page_again, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=seen,
    )
    assert [offer.linkedin_id for offer in offers_again] == ["4100000001"]


def test_description_absent_stops_working_as_filter_without_error() -> None:
    # Riesgo mitigado (plan): detalle sin «Descripción» → el filtro por
    # descripción no actúa y no lanza; las reglas de campos de tarjeta siguen.
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Consulatoria Ficticia"),
    )
    page = PageDouble(
        content=_cards_html(cards),
        url=_SEARCH_URL,
        contents={
            _view_url("4100000001"): (
                "<html><body><p>Página sin encabezados.</p></body></html>"
            )
        },
    )

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(),
        criteria=_criteria_excluding(
            description_words=("presencial",),
            companies=("Consulatoria Ficticia",),
        ),
        seen_ids=frozenset(),
    )

    assert offers[0].linkedin_id == "4100000001"
    assert offers[0].description is None
    assert offers[0].hiring_contact is None
    assert result.offers_opened == 1
    assert _view_url("4100000002") not in [
        u for u, _ in page.goto_calls if "/jobs/view/" in u
    ]


def test_hiring_contact_not_persisted(tmp_path: Path) -> None:
    # RF-09, RF-10: el contacto vive solo en memoria; el log de ejecuciones
    # no lleva nombres, ni descripción, ni HTML; sin ficheros nuevos.
    cards = (("4100000001", "Analista 1", "Datos Uno"),)
    page = PageDouble(
        content=_cards_html(cards),
        url=_SEARCH_URL,
        contents={_view_url("4100000001"): _fixture("linkedin_job_detail.html")},
    )
    brake, blocker, writer = _real_brake()

    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=brake,
        budget=_budget(),
        criteria=_criteria(),
        seen_ids=frozenset(),
    )
    brake.finish(result="completed")

    # En memoria sí está enriquecida la oferta.
    assert offers[0].description == _DETAIL_DESCRIPTION
    assert offers[0].hiring_contact == _DETAIL_CONTACT
    assert result.profiles_visited == 0
    assert blocker.block_calls == []

    assert len(writer.entries) == 1
    entry = writer.entries[0]
    keys = {field.name for field in dataclasses.fields(entry)}
    assert keys == {
        "started_at",
        "finished_at",
        "pages",
        "max_searches",
        "max_offers_opened",
        "max_profiles_visited",
        "signal",
        "result",
    }
    assert "hiring_contact" not in keys
    text = json.dumps(dataclasses.asdict(entry), default=str)
    for forbidden in (
        "hiring_contact",
        "Nuria Vega",
        "Iván Cordero",
        "Responsable de selección",
        "Conoce al equipo",
        _DETAIL_DESCRIPTION,
        "<p>",
    ):
        assert forbidden not in text

    # Sin ficheros nuevos: la recolección no escribe nada en disco.
    assert list(tmp_path.rglob("*")) == []


# Ronda 2: freno con frames vivos (RF-02, RF-03, RF-04, RNF-02; escenarios 3 y
# 4). El challenge entra como frame durante el desplazamiento; la URL del frame
# lleva un identificador de sesión que no debe aparecer en registros ni errores.

_SESSION_FRAME = (
    "https://li.protechts.net/challenge?uc=scraping&session=sesion-ficticia-31"
)
_BENIGN_FRAME = "https://www.linkedin.com/jobs/ads/frame"
_NEW_FRAME = "https://www.linkedin.com/jobs/tracking?session=sesion-ficticia-31"
_FRESH_CONTENT = "<main>Contenido leído tras el desplazamiento.</main>"


class FrameOnWheelMouse(MouseDouble):
    """Rueda que añade un frame a la página la primera vez y cambia su contenido."""

    def __init__(
        self,
        page: PageDouble,
        frame_url: str,
        *,
        content_after: str | None = None,
    ) -> None:
        super().__init__(page)
        self._frame_url = frame_url
        self._content_after = content_after

    def wheel(self, delta_x: int, delta_y: int) -> None:
        super().wheel(delta_x, delta_y)
        if self._frame_url not in [frame.url for frame in self._page.frames]:
            self._page.frames.append(FrameDouble(self._frame_url))
        if self._content_after is not None:
            self._page.content_value = self._content_after


def _page_with_frame_on_wheel(
    *,
    frame_url: str,
    content: str,
    content_after: str | None = None,
    events: list[Event] | None = None,
) -> PageDouble:
    page = PageDouble(content=content, url=_SEARCH_URL, events=events)
    page.mouse = FrameOnWheelMouse(page, frame_url, content_after=content_after)
    return page


def test_collect_cards_frena_si_el_challenge_aparece_tras_el_scroll() -> None:
    cards = (("4100000001", "Analista 1", "Datos Uno"),)
    page = _page_with_frame_on_wheel(
        frame_url=_SESSION_FRAME,
        content=_cards_html(cards),
        content_after=_FRESH_CONTENT,
    )
    brake, blocker, writer = _real_brake()
    sleeper = FakeSleeper()

    with pytest.raises(RiskDetectedError) as exc_info:
        _search(page, sleeper=sleeper).collect_cards(_SEARCH_URL, brake=brake)

    # La primera observación no ve señal; la segunda, tras el scroll, sí.
    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert page.content_calls == 2
    assert page.wheel_calls == [(0, _SCROLL_PIXELS)] * _SCROLL_STEPS
    # Sin lectura de extracción: solo pausas de inicio y entre pasos.
    assert len(sleeper.durations) == _SCROLL_STEPS + 1
    assert blocker.is_blocked
    assert len(writer.entries) == 1
    assert writer.entries[0].result == "stopped_by_risk"
    assert writer.entries[0].signal is RiskSignal.CAPTCHA
    # La URL del frame, con su identificador de sesión, no sale en nada.
    assert "sesion-ficticia-31" not in str(exc_info.value)
    assert "li.protechts.net" not in str(exc_info.value)
    serialized = json.dumps(dataclasses.asdict(writer.entries[0]), default=str)
    assert "sesion-ficticia-31" not in serialized
    assert "li.protechts.net" not in serialized
    assert _SESSION_FRAME not in serialized


def test_collect_cards_observa_dos_veces_con_frames_antes_y_despues_del_scroll() -> (
    None
):
    cards = (
        ("4100000001", "Analista 1", "Datos Uno"),
        ("4100000002", "Analista 2", "Datos Dos"),
    )
    events: list[Event] = []
    first_html = _cards_html(cards)
    page = PageDouble(
        content=first_html,
        url=_SEARCH_URL,
        events=events,
        frame_urls=(_BENIGN_FRAME,),
    )
    page.mouse = FrameOnWheelMouse(page, _NEW_FRAME, content_after=_FRESH_CONTENT)
    brake = BrakeDouble(events=events)

    offers = _search(page, sleeper=FakeSleeper()).collect_cards(
        _SEARCH_URL, brake=brake
    )

    # Cada observación recibe el HTML y los frames leídos en su momento.
    assert brake.observed_contents == [first_html, _FRESH_CONTENT]
    assert brake.frame_urls_calls == [
        (_BENIGN_FRAME,),
        (_BENIGN_FRAME, _NEW_FRAME),
    ]
    # La extracción usa la primera lectura, no la fresca.
    assert [offer.linkedin_id for offer in offers] == [
        "4100000001",
        "4100000002",
    ]
    # Orden: lectura, primera observación, scroll, espera, segunda lectura y
    # segunda observación, antes de extraer.
    kinds = [event[0] for event in events]
    observes = [index for index, kind in enumerate(kinds) if kind == "observe"]
    wheels = [index for index, kind in enumerate(kinds) if kind == "wheel"]
    contents = [index for index, kind in enumerate(kinds) if kind == "content"]
    assert len(observes) == 2
    assert contents[0] < observes[0] < wheels[0]
    assert wheels[-1] < contents[1] < observes[1]


def test_open_offer_frena_si_el_challenge_aparece_tras_la_lectura() -> None:
    card = _card("4100000031", title="Ingeniero/a de datos", company="Fábrica")
    page = _page_with_frame_on_wheel(
        frame_url=_SESSION_FRAME,
        content=_fixture("linkedin_job_detail.html"),
        content_after=_FRESH_CONTENT,
    )
    page.url = _SEARCH_URL
    brake, blocker, writer = _real_brake()

    with pytest.raises(RiskDetectedError) as exc_info:
        _search(page, sleeper=FakeSleeper()).open_offer(card, brake=brake)

    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert page.wheel_calls == [(0, _SCROLL_PIXELS)]
    assert page.content_calls == 2
    assert blocker.is_blocked
    assert writer.entries[0].result == "stopped_by_risk"
    assert "sesion-ficticia-31" not in str(exc_info.value)
    serialized = json.dumps(dataclasses.asdict(writer.entries[0]), default=str)
    assert "sesion-ficticia-31" not in serialized
    assert _SESSION_FRAME not in serialized


def test_open_offer_observa_dos_veces_y_extrae_con_la_primera_lectura() -> None:
    card = _card("4100000032", title="Ingeniero/a de datos", company="Fábrica")
    events: list[Event] = []
    first_html = _fixture("linkedin_job_detail.html")
    page = PageDouble(
        content=first_html,
        url=_SEARCH_URL,
        events=events,
        frame_urls=(_BENIGN_FRAME,),
    )
    page.mouse = FrameOnWheelMouse(page, _NEW_FRAME, content_after=_FRESH_CONTENT)
    brake = BrakeDouble(events=events)

    offer = _search(page, sleeper=FakeSleeper()).open_offer(card, brake=brake)

    assert brake.observed_contents == [first_html, _FRESH_CONTENT]
    assert brake.frame_urls_calls == [
        (_BENIGN_FRAME,),
        (_BENIGN_FRAME, _NEW_FRAME),
    ]
    # El detalle sale de la primera lectura, no de la fresca.
    assert offer.description == _DETAIL_DESCRIPTION
    assert offer.hiring_contact == _DETAIL_CONTACT
    kinds = [event[0] for event in events]
    observes = [index for index, kind in enumerate(kinds) if kind == "observe"]
    assert len(observes) == 2
    assert kinds.index("wheel") > observes[0]
    assert kinds.index("wheel") < observes[1]


# `Criteria` completo para `test_integration_chrome_session`.


def _criteria() -> Criteria:
    return Criteria(
        searches=(
            Search(
                roles=("backend",),
                locations=("Madrid",),
                modalities=(Modality.REMOTE, Modality.HYBRID),
                posted_within="f_TPR=r86400",
            ),
        ),
        limits=_limits(fit_threshold=70),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36000, desired=50000),
            modality=Modality.REMOTE,
            desired_seniority=Seniority.MID,
            company_size=(CompanySize(minimum=11, maximum=50),),
            company_trust_signals=(),
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
        ),
        rubric=Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=Rules(missing_salary_does_not_penalize=True, company_trust_signals=()),
        accepted_languages=("español",),
    )
