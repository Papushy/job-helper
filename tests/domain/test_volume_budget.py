"""Pruebas de VolumeBudget (escenario 19; TASK-04: escenarios 15-17, CB-13/14/16/18)."""

from collections.abc import Callable

from job_helper.domain.criteria import Criteria, Limits
from job_helper.domain.volume_budget import (
    HARD_MAX_OFFERS_OPENED,
    HARD_MAX_PROFILES_VISITED,
    HARD_MAX_SEARCHES,
    VolumeBudget,
    volume_budget,
)


def _assert_birth_state(budget: VolumeBudget) -> None:
    assert budget.searches == 0
    assert budget.offers_opened == 0
    assert budget.profiles_visited == 0
    assert budget.max_searches == 3
    assert budget.max_offers_opened == 30
    assert budget.max_profiles_visited == 3
    assert not budget.search_limit_reached()
    assert not budget.offer_limit_reached()
    assert not budget.profile_limit_reached()
    assert not hasattr(budget, "fit_threshold")


def test_volume_budget_signals_each_limit(
    criteria: Callable[..., Criteria],
) -> None:
    limits = criteria().limits
    born = volume_budget(limits)
    _assert_birth_state(born)

    after_one = born.record_search()
    assert born.searches == 0
    assert after_one.searches == 1
    assert not after_one.search_limit_reached()

    three_searches = born
    for _ in range(3):
        three_searches = three_searches.record_search()
    assert three_searches.searches == 3
    assert three_searches.search_limit_reached()
    assert not three_searches.offer_limit_reached()
    assert not three_searches.profile_limit_reached()

    four_searches = three_searches.record_search()
    assert four_searches.searches == 4
    assert four_searches.search_limit_reached()

    offers_budget = volume_budget(limits)
    for _ in range(29):
        offers_budget = offers_budget.record_offer_opened()
    assert offers_budget.offers_opened == 29
    assert not offers_budget.offer_limit_reached()
    assert not offers_budget.search_limit_reached()

    thirty_offers = offers_budget.record_offer_opened()
    assert thirty_offers.offers_opened == 30
    assert thirty_offers.offer_limit_reached()
    assert not thirty_offers.search_limit_reached()

    profiles_budget = volume_budget(limits)
    for _ in range(3):
        profiles_budget = profiles_budget.record_profile_visited()
    assert profiles_budget.profiles_visited == 3
    assert profiles_budget.profile_limit_reached()
    assert not profiles_budget.search_limit_reached()
    assert not profiles_budget.offer_limit_reached()


def test_hard_max_constants() -> None:
    """Límites duros no superables: 3 búsquedas, 30 ofertas, 3 perfiles (RF-16)."""
    assert HARD_MAX_SEARCHES == 3
    assert HARD_MAX_OFFERS_OPENED == 30
    assert HARD_MAX_PROFILES_VISITED == 3


def test_volume_budget_clamps_hard_limits() -> None:
    """Recorta `max_*` con `min(max(x, 0), HARD_MAX_*)`."""
    limits = Limits(
        max_searches=4,
        max_offers_opened=65,
        max_profiles_visited=12,
        fit_threshold=70,
    )

    budget = volume_budget(limits)

    assert budget.max_searches == HARD_MAX_SEARCHES == 3
    assert budget.max_offers_opened == HARD_MAX_OFFERS_OPENED == 30
    assert budget.max_profiles_visited == HARD_MAX_PROFILES_VISITED == 3
    assert budget.searches == 0
    assert budget.offers_opened == 0
    assert budget.profiles_visited == 0
    assert not hasattr(budget, "fit_threshold")


def test_volume_budget_clamps_negative_limits_to_zero() -> None:
    """CB-13: `Limits` negativos → máximo efectivo `0`, sin error."""
    limits = Limits(
        max_searches=-1,
        max_offers_opened=-10,
        max_profiles_visited=-3,
        fit_threshold=-5,
    )

    budget = volume_budget(limits)

    assert budget.max_searches == 0
    assert budget.max_offers_opened == 0
    assert budget.max_profiles_visited == 0


def test_volume_budget_preserves_limits_within_hard_max() -> None:
    """Escenario 15 + RF-15: dentro de los límites duros se respeta `Limits`."""
    limits = Limits(
        max_searches=1,
        max_offers_opened=5,
        max_profiles_visited=2,
        fit_threshold=70,
    )

    budget = volume_budget(limits)

    assert budget.max_searches == 1
    assert budget.max_offers_opened == 5
    assert budget.max_profiles_visited == 2
    assert budget.max_searches <= HARD_MAX_SEARCHES
    assert budget.max_offers_opened <= HARD_MAX_OFFERS_OPENED
    assert budget.max_profiles_visited <= HARD_MAX_PROFILES_VISITED


def test_fit_threshold_not_carried() -> None:
    """Escenario 17 + RF-16 + CB-13 + RF-17: `fit_threshold` no se copia ni altera."""
    base = {
        "max_searches": 3,
        "max_offers_opened": 30,
        "max_profiles_visited": 3,
    }

    budget = volume_budget(Limits(**base, fit_threshold=70))

    assert not hasattr(budget, "fit_threshold")
    assert budget == volume_budget(Limits(**base, fit_threshold=0))
    assert budget == volume_budget(Limits(**base, fit_threshold=100))
    assert budget == volume_budget(Limits(**base, fit_threshold=-1))


def test_zero_limits_mean_nothing_to_do() -> None:
    """CB-14 + CB-13: `max_*`=0 → límite ya alcanzado al empezar; no error."""
    limits = Limits(
        max_searches=0,
        max_offers_opened=0,
        max_profiles_visited=0,
        fit_threshold=70,
    )

    budget = volume_budget(limits)

    assert budget.max_searches == 0
    assert budget.max_offers_opened == 0
    assert budget.max_profiles_visited == 0
    assert budget.searches == 0
    assert budget.offers_opened == 0
    assert budget.profiles_visited == 0
    assert budget.search_limit_reached()
    assert budget.offer_limit_reached()
    assert budget.profile_limit_reached()


def test_record_methods_immutable_and_beyond_max_stays_reached() -> None:
    """TASK-04 + CB-16 + CB-18: `record_*` intactos; `*_limit_reached` intacto."""
    budget = volume_budget(
        Limits(
            max_searches=1,
            max_offers_opened=1,
            max_profiles_visited=1,
            fit_threshold=70,
        )
    )

    searched = budget.record_search().record_search()
    assert budget.searches == 0
    assert searched.searches == 2
    assert searched.max_searches == 1
    assert searched.search_limit_reached()

    opened = budget.record_offer_opened().record_offer_opened()
    assert budget.offers_opened == 0
    assert opened.offers_opened == 2
    assert opened.max_offers_opened == 1
    assert opened.offer_limit_reached()

    visited = budget.record_profile_visited().record_profile_visited()
    assert budget.profiles_visited == 0
    assert visited.profiles_visited == 2
    assert visited.max_profiles_visited == 1
    assert visited.profile_limit_reached()
