"""Raíz de composición: crea las dependencias concretas de cada caso de uso."""

from job_helper.bootstrap.daily_shortlist import build_daily_shortlist_service
from job_helper.bootstrap.purge_old_offers import build_purge_old_offers_service

__all__ = ["build_daily_shortlist_service", "build_purge_old_offers_service"]
