"""Raíz de composición: crea las dependencias concretas de cada caso de uso."""

from job_helper.bootstrap.daily_shortlist import build_daily_shortlist_service

__all__ = ["build_daily_shortlist_service"]
