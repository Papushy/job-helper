"""Oferta de empleo publicada en LinkedIn."""

from __future__ import annotations

from job_helper.domain.modality import Modality
from job_helper.domain.model import DomainModel


class AnnualSalary(DomainModel):
    minimum: int | None
    maximum: int | None


class JobOffer(DomainModel):
    linkedin_id: str
    title: str
    company: str
    modality: Modality
    url: str
    location: str | None = None
    description: str | None = None
    hiring_contact: str | None = None
    salary: AnnualSalary | None = None
    seniority: str | None = None
    contract_type: str | None = None
    sector: str | None = None
