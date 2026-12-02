"""Pruebas de `LinkedInJobSearch` con dobles de página y HTML en fixture.

Sin red ni LinkedIn real; `HumanPacer` con semilla + `sleep` fake; `RunBrake`
con `RunBlocker`/`RunLogWriter` dobles en memoria y reloj falso; señales de
riesgo simuladas. Escenarios 7, 8, 14-16, 18-24 de la spec (TASK-05). Solo
lectura: nada escrito en la página, sin `click`, sin login, sin perfiles, sin
abrir oferta en detalle; límites duros 3/30/3; `fit_threshold` no transportado;
URL registrada sin consulta ni fragmento; nada persistido salvo el freno.
"""

from __future__ import annotations

import inspect
import random
from collections.abc import Callable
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

# Métodos de Playwright que nunca deben usarse: nada escrito, sin acciones ni
# login, sin perfil real, sin perfiles, sin abrir oferta en detalle.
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


class PageDouble:
    """Doble de Playwright `Page`; sin red; método no permitido se registra."""

    def __init__(
        self,
        *,
        url: str = _SEARCH_URL,
        title: str = _TITLE,
        content: str = "",
        redirects: dict[str, str] | None = None,
        events: list[Event] | None = None,
    ) -> None:
        self.unknown_calls: list[str] = []
        self.url = url
        self.title_value = title
        self.content_value = content
        self._redirects = redirects or {}
        self.events = events if events is not None else []
        self.goto_calls: list[tuple[str, str | None]] = []
        self.wait_for_load_state_calls: list[str | None] = []
        self.evaluate_calls: list[tuple[str, Any]] = []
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

    def evaluate(self, script: str, arg: Any = None, *_: Any, **__: Any) -> None:
        self.evaluate_calls.append((script, arg))
        self.events.append(("evaluate", script, arg))

    def content(self) -> str:
        self.content_calls += 1
        self.events.append(("content", self.content_calls))
        return self.content_value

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
        self.events = events if events is not None else []
        self._risky = risky
        self._error = error

    def observe(self, *, url: str, title: str) -> None:
        self.observe_calls.append((url, title))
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


# Escenario 7: por cada búsqueda abrir y scroll (RF-08, RF-09, RF-10)


def test_collect_cards_goto_wait_and_scroll() -> None:
    page = PageDouble(content=_fixture("linkedin_jobs_page.html"), url=_SEARCH_URL)
    sleeper = FakeSleeper()
    brake = BrakeDouble()
    search = _search(page, sleeper=sleeper)

    offers = search.collect_cards(_SEARCH_URL, brake=brake)

    assert page.goto_calls == [(_SEARCH_URL, "load")]
    assert page.wait_for_load_state_calls == ["load", "load"]
    assert page.title_calls == 1
    # Freno antes de scroll/extracción; URL real tras navegar; título de página.
    assert brake.observe_calls == [(page.url, _TITLE)]
    # Scroll en pasos con `window.scrollBy`; nada escrito en la página.
    assert len(page.evaluate_calls) == _SCROLL_STEPS
    assert all(arg == _SCROLL_PIXELS for _, arg in page.evaluate_calls)
    assert all("scrollBy" in script for script, _ in page.evaluate_calls)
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
    # Freno antes de scroll/extracción.
    assert kinds.index("observe") < kinds.index("evaluate")
    assert kinds.index("observe") < kinds.index("content")
    # `wait_until="load"`, no `networkidle`.
    assert page.wait_for_load_state_calls == ["load", "load"]
    assert page.goto_calls[0][1] == "load"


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
    # Scroll en N pasos con `window.scrollBy`; nada escrito en la página.
    assert len(first_page.evaluate_calls) == steps
    assert all(arg == _SCROLL_PIXELS for _, arg in first_page.evaluate_calls)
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
    assert len(page.evaluate_calls) == 1
    assert page.evaluate_calls[0][1] == 123
    assert len(sleeper.durations) == 3  # startup + 1 entre pasos + lectura


def test_sleep_default_is_infrastructure_sleep_and_injectable() -> None:
    assert callable(sleep)
    params = inspect.signature(LinkedInJobSearch.__init__).parameters
    assert params["sleeper"].default is sleep
    assert params["scroll_steps"].default == 3
    assert params["scroll_pixels"].default == 800
    assert params["wait_until"].default == "load"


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


def test_collect_offers_empty_page_advances_no_offers() -> None:
    page = PageDouble(content=_fixture("linkedin_jobs_empty.html"), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL],
        brake=BrakeDouble(),
        budget=_budget(max_searches=1, max_offers_opened=10),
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

    offers, result = search.collect_offers(urls, brake=BrakeDouble(), budget=budget)

    # No más de `max_searches` páginas; `record_search` por página abierta.
    assert len(page.goto_calls) == 2
    assert result.searches == 2
    # Total ofertas ≤ `max_offers_opened`; `record_offer_opened` por emitida.
    assert len(offers) == 5
    assert result.offers_opened == 5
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
        ["u1", "u2"], brake=BrakeDouble(), budget=_budget()
    )
    assert len(offers) == 1
    assert offers[0].linkedin_id == "77"


def test_collect_offers_max_offers_zero_emits_nothing() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL], brake=BrakeDouble(), budget=_budget(max_offers_opened=0)
    )
    assert offers == ()
    assert result.offers_opened == 0
    # No error; página abierta pero ninguna oferta emitida.
    assert result.searches == 1


def test_collect_offers_max_searches_zero_opens_nothing() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL, _SEARCH_URL], brake=BrakeDouble(), budget=_budget(max_searches=0)
    )
    assert offers == ()
    assert page.goto_calls == []  # no se abre nada
    assert result.searches == 0
    assert result.offers_opened == 0


def test_collect_offers_offers_opened_capped_below_card_count() -> None:
    page = PageDouble(content=_many_cards_html(10), url=_SEARCH_URL)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL], brake=BrakeDouble(), budget=_budget(max_offers_opened=3)
    )
    assert len(offers) == 3
    assert result.offers_opened == 3
    assert result.offer_limit_reached()


def test_collect_offers_search_limit_reached_at_start() -> None:
    page = PageDouble(content=_many_cards_html(5), url=_SEARCH_URL)
    already = _budget(searches=3, max_searches=3)
    offers, result = _search(page, sleeper=FakeSleeper()).collect_offers(
        [_SEARCH_URL], brake=BrakeDouble(), budget=already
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
        urls, brake=BrakeDouble(), budget=hand_built
    )

    assert len(page.goto_calls) == HARD_MAX_SEARCHES == 3
    assert result.searches == 3
    assert len(offers) == HARD_MAX_OFFERS_OPENED == 30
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
        [_SEARCH_URL], brake=BrakeDouble(), budget=negative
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
    assert page.evaluate_calls == []  # no scroll tras el freno
    assert sleeper.durations == []  # no `startup_delay` tras el freno
    assert page.content_calls == 0  # no extracción tras el freno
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
    assert page.evaluate_calls == []
    assert sleeper.durations == []
    assert page.content_calls == 0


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
    assert page.evaluate_calls == []
    assert sleeper.durations == []
    assert page.content_calls == 0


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

    offers, _ = search.collect_offers(urls, brake=brake, budget=_budget())

    kinds = [event[0] for event in events]
    observes = [event for event in events if event[0] == "observe"]
    # `observe` se llama en cada página; sin señal se continúa.
    assert len(observes) == len(urls) == kinds.count("observe")
    assert [event[1] for event in observes] == urls  # URL real tras navegar
    assert [event[2] for event in observes] == [_TITLE] * len(urls)
    assert offers
    # `observe` antes de scroll/extracción en cada página.
    assert kinds.index("observe") < kinds.index("evaluate")
    assert kinds.index("observe") < kinds.index("content")
    assert len(brake.observe_calls) == len(urls)  # `collect_offers` usa `collect_cards`

    # Por página: `goto`/carga → `observe` → `evaluate` → `content`.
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
            if "evaluate" in page_kinds:
                assert observed < page_kinds.index("evaluate")
            if "content" in page_kinds:
                assert observed < page_kinds.index("content")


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
            urls, brake=brake, budget=_budget()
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
    assert page.evaluate_calls == []
    assert page.content_calls == 0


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
    class BrokenPage(PageDouble):
        def __init__(self, where: str) -> None:
            super().__init__(content="", url=_SEARCH_URL)
            self.where = where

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

        def evaluate(self, script: str, arg: Any = None, *_: Any, **__: Any) -> None:
            if self.where == "evaluate":
                raise RuntimeError("evaluate falló")
            super().evaluate(script, arg)

        def content(self) -> str:
            if self.where == "content":
                raise RuntimeError("content falló")
            return super().content()

    for where in ("goto", "wait_for_load_state", "title", "evaluate", "content"):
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

    offers, result = search.collect_offers([_SEARCH_URL], brake=brake, budget=_budget())

    # Nada escrito; ninguna acción; sin login; sin perfiles; sin oferta en detalle.
    assert page.unknown_calls == []
    assert not _FORBIDDEN_PAGE_CALLS.intersection(page.unknown_calls)
    used_kinds = {event[0] for event in events}
    assert not _FORBIDDEN_PAGE_CALLS.intersection(used_kinds)
    assert used_kinds <= {
        "goto",
        "wait_for_load_state",
        "observe",
        "title",
        "evaluate",
        "content",
    }
    # `evaluate` solo con el script de scroll read-only; nada escrito.
    assert all("scrollBy" in script for script, _ in page.evaluate_calls)
    # `goto` solo a la búsqueda construida; no login; no `/jobs/view/`; no perfiles.
    assert [u for u, _ in page.goto_calls] == [_SEARCH_URL]
    assert all("/login" not in u and "/authwall" not in u for u, _ in page.goto_calls)
    assert all("/jobs/view/" not in u for u, _ in page.goto_calls)
    assert all("/in/" not in u for u, _ in page.goto_calls)
    # No `record_profile_visited`; no oferta abierta en detalle; `goto` solo búsqueda.
    assert result.profiles_visited == 0
    assert offers
    assert page.goto_calls == [(_SEARCH_URL, "load")]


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
        [_SEARCH_URL], brake=brake, budget=volume_budget(criteria.limits)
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

    offers, budget = search.collect_offers([url], brake=brake, budget=_budget())

    # Solo campos mínimos; sin datos personales; sin inventar.
    for offer in offers:
        assert offer.modality is Modality.UNKNOWN
        assert offer.description is None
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
