"""Freno de ejecuciones ante señales de riesgo y registro de su resultado."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from typing import get_args
from urllib.parse import urlsplit, urlunsplit

from job_helper.application.run_blocker import RunBlocker
from job_helper.application.run_log_writer import (
    PageVisit,
    RunLogEntry,
    RunLogWriter,
    RunNotice,
)
from job_helper.domain.criteria import Limits
from job_helper.domain.risk_signal import RiskDetection, RiskSignal, detect_risk


class RunBlockedError(Exception):
    """La ejecución no puede empezar mientras persista el bloqueo."""


class RiskDetectedError(Exception):
    """Una señal de riesgo frenó la ejecución y activó el bloqueo."""

    def __init__(self, signal: RiskSignal) -> None:
        self.signal = signal
        message = {
            RiskSignal.CAPTCHA: "LinkedIn pidió verificación.",
            RiskSignal.UNUSUAL_ACTIVITY: (
                "LinkedIn detectó actividad inusual; revisa la cuenta."
            ),
            RiskSignal.SESSION_CLOSED: (
                "La sesión de LinkedIn está cerrada; inicia sesión de nuevo."
            ),
        }[signal]
        super().__init__(message)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RunBrake:
    """Controla una única ejecución y garantiza su registro al terminar."""

    def __init__(
        self,
        blocker: RunBlocker,
        log_writer: RunLogWriter,
        *,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._blocker = blocker
        self._log_writer = log_writer
        self._clock = clock
        self._started = False
        self._ended = False
        self._started_at: datetime | None = None
        self._pages: list[PageVisit] = []
        self._notices: list[RunNotice] = []
        self._max_searches = 0
        self._max_offers_opened = 0
        self._max_profiles_visited = 0

    def start(self, *, limits: Limits) -> None:
        """Empieza la ejecución salvo que exista un bloqueo persistente."""
        if self._started:
            raise RuntimeError("Un RunBrake solo admite una ejecución.")
        if self._blocker.blocked():
            raise RunBlockedError(
                "La ejecución está bloqueada; borra manualmente el bloqueo para "
                "poder reanudarla."
            )

        self._started_at = self._clock()
        self._max_searches = limits.max_searches
        self._max_offers_opened = limits.max_offers_opened
        self._max_profiles_visited = limits.max_profiles_visited
        self._started = True

    def observe(
        self,
        *,
        url: str,
        title: str,
        visible_frame_urls: Iterable[str] = (),
    ) -> None:
        """Registra una página y frena la ejecución si presenta riesgo.

        Las URLs de los frames visibles solo se usan para detectar riesgo; no
        entran en el registro de la ejecución, ni en el bloqueo ni en los errores.
        """
        self._require_active_run()
        visited_at = self._clock()
        split_url = urlsplit(url)
        sanitized_url = urlunsplit(
            (split_url.scheme, split_url.netloc, split_url.path, "", "")
        )
        self._pages.append(PageVisit(url=sanitized_url, visited_at=visited_at))

        detection = detect_risk(
            url=url, title=title, visible_frame_urls=visible_frame_urls
        )
        if detection is None:
            return

        self._ended = True
        self._blocker.block(signal=detection.signal.value, when=visited_at)
        self._write_run_log(
            finished_at=self._clock(),
            detection=detection,
            result="stopped_by_risk",
        )
        raise RiskDetectedError(detection.signal)

    def notice(self, code: RunNotice) -> None:
        """Añade un aviso de la ejecución. Cada aviso aparece una sola vez."""
        self._require_active_run()
        if code not in get_args(RunNotice):
            raise ValueError("Aviso de ejecución desconocido.")
        if code not in self._notices:
            self._notices.append(code)

    def finish(self, *, result: str) -> None:
        """Termina la ejecución sin señal y escribe su único registro."""
        self._require_active_run()
        finished_at = self._clock()
        self._ended = True
        self._write_run_log(finished_at=finished_at, detection=None, result=result)

    def _require_active_run(self) -> None:
        if not self._started or self._ended:
            raise RuntimeError("No hay una ejecución activa.")

    def _write_run_log(
        self,
        *,
        finished_at: datetime,
        detection: RiskDetection | None,
        result: str,
    ) -> None:
        assert self._started_at is not None
        self._log_writer.write(
            RunLogEntry(
                started_at=self._started_at,
                finished_at=finished_at,
                pages=tuple(self._pages),
                max_searches=self._max_searches,
                max_offers_opened=self._max_offers_opened,
                max_profiles_visited=self._max_profiles_visited,
                signal=detection.signal if detection is not None else None,
                result=result,
                signal_marker=detection.marker if detection is not None else None,
                signal_origin=detection.origin if detection is not None else None,
                notices=tuple(self._notices),
            )
        )


def build_run_brake(
    blocker: RunBlocker,
    log_writer: RunLogWriter,
    *,
    clock: Callable[[], datetime] = utc_now,
) -> RunBrake:
    return RunBrake(blocker, log_writer, clock=clock)
