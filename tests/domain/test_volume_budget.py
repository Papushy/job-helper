"""Pruebas de VolumeBudget (escenario 19)."""

from collections.abc import Callable

from job_helper.domain.criteria import Criteria
from job_helper.domain.volume_budget import VolumeBudget, volume_budget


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
