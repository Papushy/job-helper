"""Fixtures de fábrica para pruebas de dominio."""

from __future__ import annotations

from collections.abc import Callable

import pytest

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
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import Modality
from job_helper.domain.seniority import Seniority

_TRUST_SIGNALS: tuple[str, ...] = (
    "verified_page",
    "employee_count",
    "company_age",
    "recruitment_agency_or_consultancy",
    "repost",
)


@pytest.fixture
def offer() -> Callable[..., JobOffer]:
    """Oferta de partida de la spec; admite sustituir campos por palabra clave."""

    def _offer(**kwargs: object) -> JobOffer:
        defaults: dict[str, object] = {
            "linkedin_id": "1001",
            "title": "Desarrollador backend",
            "company": "Ejemplo Software S.L.",
            "location": "Madrid",
            "modality": Modality.REMOTE,
            "description": "APIs HTTP en Python.",
            "salary": None,
            "seniority": None,
            "contract_type": None,
            "sector": None,
            "url": "https://www.linkedin.com/jobs/view/1001",
        }
        defaults.update(kwargs)
        return JobOffer(**defaults)  # type: ignore[arg-type]

    return _offer


@pytest.fixture
def exclusions() -> Callable[..., Exclusions]:
    """Ocho listas de exclusión vacías; admite sustituir campos por palabra clave."""

    def _exclusions(**kwargs: object) -> Exclusions:
        defaults: dict[str, object] = {
            "title_words": (),
            "description_words": (),
            "technologies": (),
            "required_languages": (),
            "seniority": (),
            "companies": (),
            "sectors": (),
            "contract_types": (),
        }
        defaults.update(kwargs)
        return Exclusions(**defaults)  # type: ignore[arg-type]

    return _exclusions


@pytest.fixture
def criteria(exclusions: Callable[..., Exclusions]) -> Callable[..., Criteria]:
    """Criterios de partida de la spec; admite sustituir campos por palabra clave."""

    def _criteria(**kwargs: object) -> Criteria:
        rubric = Rubric(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        )
        defaults: dict[str, object] = {
            "searches": (
                Search(
                    roles=("desarrollador backend",),
                    locations=("Madrid",),
                    modalities=(Modality.REMOTE, Modality.HYBRID),
                    posted_within="f_TPR=r86400",
                ),
            ),
            "limits": Limits(
                max_searches=3,
                max_offers_opened=30,
                max_profiles_visited=3,
                fit_threshold=70,
            ),
            "preferences": Preferences(
                locations=("Madrid",),
                salary=SalaryPreference(minimum=36000, desired=50000),
                modality=Modality.REMOTE,
                desired_seniority=Seniority.MID,
                company_size=(
                    CompanySize(minimum=11, maximum=50),
                    CompanySize(minimum=51, maximum=200),
                ),
                company_trust_signals=_TRUST_SIGNALS,
            ),
            "exclusions": exclusions(),
            "rubric": rubric,
            "rules": Rules(
                missing_salary_does_not_penalize=True,
                company_trust_signals=_TRUST_SIGNALS,
            ),
            "accepted_languages": ("español", "inglés", "alemán"),
        }
        defaults.update(kwargs)
        return Criteria(**defaults)  # type: ignore[arg-type]

    return _criteria
