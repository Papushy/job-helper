"""Oferta de empleo publicada en LinkedIn."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.domain.modality import Modality


@dataclass(frozen=True, slots=True, kw_only=True)
class AnnualSalary:
    minimum: int | None
    maximum: int | None


@dataclass(frozen=True, slots=True, kw_only=True)
class JobOffer:
    linkedin_id: str
    title: str
    company: str
    modality: Modality
    url: str
    location: str | None = None
    description: str | None = None
    salary: AnnualSalary | None = None
    seniority: str | None = None
    contract_type: str | None = None
    sector: str | None = None
