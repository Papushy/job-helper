"""Pruebas de inmutabilidad (escenarios 4 y 5)."""

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria, Rubric
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.volume_budget import volume_budget


def test_domain_objects_are_frozen(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    o = offer()
    original_title = o.title
    with pytest.raises(ValidationError):
        o.title = "x"  # type: ignore[misc]
    assert o.title == original_title

    c = criteria()
    original_langs = c.accepted_languages
    with pytest.raises(ValidationError):
        c.accepted_languages = ()  # type: ignore[misc]
    assert c.accepted_languages == original_langs

    rubric = Rubric(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )
    with pytest.raises(ValidationError):
        rubric.stack_fit = 0  # type: ignore[misc]
    assert rubric.stack_fit == 30

    budget = volume_budget(c.limits)
    original_searches = budget.searches
    with pytest.raises(ValidationError):
        budget.searches = 1  # type: ignore[misc]
    assert budget.searches == original_searches


def test_unknown_field_is_rejected(
    offer: Callable[..., JobOffer],
) -> None:
    with pytest.raises(ValidationError):
        offer(unknown_field="x")  # type: ignore[call-arg]


def test_positional_construction_fails() -> None:
    with pytest.raises(TypeError):
        JobOffer(
            "1001",
            "Desarrollador backend",
            "Ejemplo Software S.L.",
            Modality.REMOTE,
            "https://www.linkedin.com/jobs/view/1001",
        )
