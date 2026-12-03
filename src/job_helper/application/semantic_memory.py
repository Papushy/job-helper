"""Puerto de la memoria semántica del perfil y de las ofertas puntuadas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class OfferMemory:
    """Lo que la memoria guarda de una oferta puntuada.

    No tiene campo para el contacto de contratación: ese dato no sale
    de la oferta hacia la memoria.
    """

    linkedin_id: str
    title: str
    company: str
    url: str
    description: str | None
    total: int


@runtime_checkable
class SemanticMemory(Protocol):
    """Registra el perfil y las ofertas puntuadas."""

    def remember_profile(self, text: str) -> None:
        """Reemplaza el registro previo del perfil por `text`."""
        ...

    def remember_offer(self, record: OfferMemory) -> None: ...
