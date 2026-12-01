"""Pruebas de JobOffer, AnnualSalary y Modality (escenario 4)."""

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
        seniority="mid",
        contract_type="indefinido",
        sector="software",
    )
    assert detailed.salary is not None
    assert detailed.salary.minimum == 36000
    assert detailed.salary.maximum == 50000
    assert detailed.location == "Madrid"
    assert detailed.description == "APIs HTTP en Python."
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
