"""Niveles de seniority de una oferta y de las preferencias."""

from __future__ import annotations

from enum import StrEnum


class Seniority(StrEnum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
