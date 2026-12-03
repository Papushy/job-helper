"""Pruebas de Criteria y estructuras relacionadas (escenario 3)."""

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria, Exclusions, Preferences
from job_helper.domain.modality import Modality
from job_helper.domain.seniority import Seniority


def test_desired_seniority_is_required_in_preferences() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Preferences(  # type: ignore[call-arg]
            locations=("Madrid",),
            salary={"minimum": 36000, "desired": 50000},
            modality=Modality.REMOTE,
            company_size=(),
            company_trust_signals=(),
        )
    assert "desired_seniority" in str(exc_info.value)


@pytest.mark.parametrize("level", list(Seniority))
def test_desired_seniority_accepts_the_three_levels(
    criteria: Callable[..., Criteria],
    level: Seniority,
) -> None:
    preferences = criteria().preferences.model_copy(update={"desired_seniority": level})
    assert criteria(preferences=preferences).preferences.desired_seniority is level


def test_criteria_round_trip(
    criteria: Callable[..., Criteria],
    exclusions: Callable[..., Exclusions],
) -> None:
    configured = criteria(
        exclusions=exclusions(
            title_words=("prácticas",),
            description_words=("sin remunerar",),
            technologies=("cobol",),
            required_languages=("alemán",),
            seniority=("director",),
            companies=("Ejemplo Selección S.A.",),
            sectors=("juego de azar",),
            contract_types=("autónomo",),
        ),
    )

    search = configured.searches[0]
    assert search.roles == ("desarrollador backend",)
    assert search.locations == ("Madrid",)
    assert search.modalities == (Modality.REMOTE, Modality.HYBRID)
    assert search.posted_within == "f_TPR=r86400"

    limits = configured.limits
    assert limits.max_searches == 3
    assert limits.max_offers_opened == 30
    assert limits.max_profiles_visited == 3
    assert limits.fit_threshold == 70

    prefs = configured.preferences
    assert prefs.salary.minimum == 36000
    assert prefs.salary.desired == 50000
    assert prefs.modality == Modality.REMOTE
    assert prefs.locations == ("Madrid",)
    assert prefs.company_size[0].minimum == 11
    assert prefs.company_size[0].maximum == 50
    assert prefs.company_size[1].minimum == 51
    assert prefs.company_size[1].maximum == 200
    assert prefs.company_trust_signals == (
        "verified_page",
        "employee_count",
        "company_age",
        "recruitment_agency_or_consultancy",
        "repost",
    )

    assert configured.rules.company_trust_signals == (
        "verified_page",
        "employee_count",
        "company_age",
        "recruitment_agency_or_consultancy",
        "repost",
    )
    assert configured.rules.missing_salary_does_not_penalize is True

    exc = configured.exclusions
    assert exc.title_words == ("prácticas",)
    assert exc.description_words == ("sin remunerar",)
    assert exc.technologies == ("cobol",)
    assert exc.required_languages == ("alemán",)
    assert exc.seniority == ("director",)
    assert exc.companies == ("Ejemplo Selección S.A.",)
    assert exc.sectors == ("juego de azar",)
    assert exc.contract_types == ("autónomo",)

    assert configured.accepted_languages == ("español", "inglés", "alemán")

    rubric = configured.rubric
    assert rubric.stack_fit == 30
    assert rubric.seniority == 15
    assert rubric.modality_and_location == 15
    assert rubric.salary == 15
    assert rubric.company_trust == 15
    assert rubric.company_size == 10
