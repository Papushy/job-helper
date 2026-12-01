"""Pruebas de deduplicate_offers (escenario 18)."""

from collections.abc import Callable

from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.job_offer import JobOffer


def test_deduplicate_by_linkedin_id(
    offer: Callable[..., JobOffer],
) -> None:
    o1a = offer(linkedin_id="1", title="Backend")
    o1b = offer(linkedin_id="1", title="Otro")
    o2 = offer(linkedin_id="2", title="Backend")
    batch = (o1a, o1b, o2)

    seen_a = {"3"}
    seen_a_copy = seen_a.copy()
    result_a = deduplicate_offers(batch, seen_a)
    assert [o.linkedin_id for o in result_a] == ["1", "2"]
    assert seen_a == seen_a_copy

    seen_b = {"2"}
    seen_b_copy = seen_b.copy()
    result_b = deduplicate_offers(batch, seen_b)
    assert [o.linkedin_id for o in result_b] == ["1"]
    assert seen_b == seen_b_copy

    result_c = deduplicate_offers((), set())
    assert result_c == ()
