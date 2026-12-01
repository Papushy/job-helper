"""Pruebas de inmutabilidad (escenario 5)."""

import dataclasses
from collections.abc import Callable

import pytest

from job_helper.domain.criteria import Criteria, Rubric
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.volume_budget import volume_budget


def test_domain_objects_are_frozen(
    offer: Callable[..., JobOffer],
    criteria: Callable[..., Criteria],
) -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        offer().title = "x"  # type: ignore[misc]

    with pytest.raises(dataclasses.FrozenInstanceError):
        criteria().accepted_languages = ()  # type: ignore[misc]

    rubric = Rubric(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        rubric.stack_fit = 0  # type: ignore[misc]

    budget = volume_budget(criteria().limits)
    with pytest.raises(dataclasses.FrozenInstanceError):
        budget.searches = 1  # type: ignore[misc]
