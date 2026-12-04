"""Contrato del registro de ejecuciones y sus páginas visitadas."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, runtime_checkable

from job_helper.domain.risk_signal import RiskOrigin, RiskSignal

RunNotice = Literal["zero_cards"]


@dataclass(frozen=True, slots=True)
class PageVisit:
    url: str
    visited_at: datetime


@dataclass(frozen=True, slots=True)
class RunLogEntry:
    started_at: datetime
    finished_at: datetime
    pages: tuple[PageVisit, ...]
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int
    signal: RiskSignal | None
    result: str
    signal_marker: str | None = None
    signal_origin: RiskOrigin | None = None
    notices: tuple[RunNotice, ...] = ()


@runtime_checkable
class RunLogWriter(Protocol):
    """Escribe el registro de una ejecución terminada."""

    def write(self, entry: RunLogEntry) -> None: ...
