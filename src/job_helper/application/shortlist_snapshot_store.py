"""Puerto de lectura y escritura de la instantánea de la última shortlist."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.generate_application import ShortlistSnapshot


@runtime_checkable
class ShortlistSnapshotStore(Protocol):
    """Carga o guarda la instantánea persistida en `data/`."""

    def load(self) -> ShortlistSnapshot: ...

    def save(self, snapshot: ShortlistSnapshot) -> None: ...
