"""Puerto de lectura del perfil local."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ProfileSource(Protocol):
    """Devuelve el texto del perfil. Un fallo de lectura lanza error técnico."""

    def load(self) -> str: ...
