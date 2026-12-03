"""Estado de una oferta frente a la persona, identificada por su ID de LinkedIn."""

from __future__ import annotations

from enum import StrEnum


class OfferState(StrEnum):
    VISTO = "visto"
    RECHAZADO = "rechazado"
    APLICADO = "aplicado"
