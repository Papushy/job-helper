"""Raíz de composición: crea las dependencias concretas de cada caso de uso."""

from job_helper.bootstrap.daily_shortlist import build_daily_shortlist_service
from job_helper.bootstrap.generate_application_documents import (
    GenerateApplicationDocumentsError,
    build_generate_application_documents_service,
    run_generate_application_documents,
)
from job_helper.bootstrap.list_daily_shortlist import (
    DailyShortlistError,
    first_login,
    list_daily_shortlist,
)
from job_helper.bootstrap.purge_old_offers import build_purge_old_offers_service

__all__ = [
    "DailyShortlistError",
    "GenerateApplicationDocumentsError",
    "build_daily_shortlist_service",
    "build_generate_application_documents_service",
    "build_purge_old_offers_service",
    "first_login",
    "list_daily_shortlist",
    "run_generate_application_documents",
]
