"""Pruebas de JobOffer, AnnualSalary y Modality (escenario 4, RF-05)."""

import pytest
from pydantic import ValidationError

from job_helper.domain.job_offer import AnnualSalary, JobOffer
from job_helper.domain.modality import Modality


def test_job_offer_optional_fields_stay_empty() -> None:
    sparse = JobOffer(
        linkedin_id="1001",
        title="Desarrollador backend",
        company="Ejemplo Software S.L.",
        modality=Modality.UNKNOWN,
        url="https://www.linkedin.com/jobs/view/1001",
    )
    assert sparse.linkedin_id == "1001"
    assert sparse.title == "Desarrollador backend"
    assert sparse.company == "Ejemplo Software S.L."
    assert sparse.modality == Modality.UNKNOWN
    assert sparse.url == "https://www.linkedin.com/jobs/view/1001"
    assert sparse.location is None
    assert sparse.description is None
    # RF-05: `hiring_contact` existe y por defecto es `None`.
    assert sparse.hiring_contact is None
    assert sparse.salary is None
    assert sparse.seniority is None
    assert sparse.contract_type is None
    assert sparse.sector is None

    detailed = JobOffer(
        linkedin_id="1001",
        title="Desarrollador backend",
        company="Ejemplo Software S.L.",
        modality=Modality.UNKNOWN,
        url="https://www.linkedin.com/jobs/view/1001",
        salary=AnnualSalary(minimum=36000, maximum=50000),
        location="Madrid",
        description="APIs HTTP en Python.",
        hiring_contact="Lucía Fernández · Responsable de selección",
        seniority="mid",
        contract_type="indefinido",
        sector="software",
    )
    assert detailed.salary is not None
    assert detailed.salary.minimum == 36000
    assert detailed.salary.maximum == 50000
    assert detailed.location == "Madrid"
    assert detailed.description == "APIs HTTP en Python."
    assert detailed.hiring_contact == "Lucía Fernández · Responsable de selección"
    assert detailed.seniority == "mid"
    assert detailed.contract_type == "indefinido"
    assert detailed.sector == "software"

    assert {member.value for member in Modality} == {
        "remote",
        "hybrid",
        "onsite",
        "unknown",
    }
    for member in Modality:
        assert member == member.value


# RF-05: la oferta enriquecida conserva los campos de la tarjeta


def test_enriched_offer_keeps_card_fields() -> None:
    card = JobOffer(
        linkedin_id="1001",
        title="Desarrollador backend",
        company="Ejemplo Software S.L.",
        modality=Modality.UNKNOWN,
        url="https://www.linkedin.com/jobs/view/1001",
        location="Madrid, España",
    )
    enriched = card.model_copy(
        update={
            "description": "Diseñar APIs HTTP en Python.",
            "hiring_contact": "Lucía Fernández · Responsable de selección",
        }
    )

    assert enriched.linkedin_id == card.linkedin_id
    assert enriched.title == card.title
    assert enriched.company == card.company
    assert enriched.location == card.location
    assert enriched.modality == card.modality
    assert enriched.url == card.url
    assert enriched.description == "Diseñar APIs HTTP en Python."
    assert enriched.hiring_contact == "Lucía Fernández · Responsable de selección"
    # La tarjeta original no se modifica: modelo congelado.
    assert card.description is None
    assert card.hiring_contact is None


# R-TST-01: el modelo sigue rechazando campos no declarados


def test_job_offer_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        JobOffer(
            linkedin_id="1001",
            title="Desarrollador backend",
            company="Ejemplo Software S.L.",
            modality=Modality.UNKNOWN,
            url="https://www.linkedin.com/jobs/view/1001",
            applicant_name="Persona solicitante",
        )  # type: ignore[call-arg]
