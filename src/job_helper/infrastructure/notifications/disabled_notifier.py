"""Adaptador inactivo del puerto `ShortlistNotifier`."""

from __future__ import annotations

from job_helper.domain.shortlist import Shortlist


class DisabledShortlistNotifier:
    """Satisface `ShortlistNotifier` sin enviar nada ni leer el entorno."""

    def notify(self, shortlist: Shortlist) -> None:
        """Descarta la shortlist."""
        del shortlist
