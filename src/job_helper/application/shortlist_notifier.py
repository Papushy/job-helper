"""Puerto de notificación de la shortlist diaria."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.shortlist import Shortlist


@runtime_checkable
class ShortlistNotifier(Protocol):
    """Envía la shortlist construida fuera del caso de uso principal.

    No sustituye la shortlist devuelta al llamante: un fallo de envío no debe
    alterar el resultado del caso de uso.
    """

    def notify(self, shortlist: Shortlist) -> None:
        """Notifica la shortlist. Los errores de transporte no se propagan."""
        ...
