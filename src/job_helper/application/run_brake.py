"""Freno de ejecuciones ante señales de riesgo y registro de su resultado."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from job_helper.application.run_blocker import RunBlocker
from job_helper.application.run_log_writer import PageVisit, RunLogEntry, RunLogWriter
from job_helper.domain.criteria import Limits
from job_helper.domain.risk_signal import RiskSignal, detect_risk


class RunBlockedError(Exception):
    """La ejecución no puede empezar mientras persista el bloqueo."""


class RiskDetectedError(Exception):
    """Una señal de riesgo frenó la ejecución y activó el bloqueo."""

    def __init__(self, signal: RiskSignal) -> None:
        self.signal = signal
        message = {
            RiskSignal.CAPTCHA: (
                "LinkedIn pidió verificación; resuélvela en la ventana y vuelve "
                "a ejecutar."
            ),
            RiskSignal.UNUSUAL_ACTIVITY: (
                "LinkedIn detectó actividad inusual; revisa la cuenta y vuelve "
                "a ejecutar."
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
        content: str = "",
        frame_urls: Iterable[str] = (),
    ) -> None:
        """Registra una página y frena la ejecución si presenta riesgo.

        Las URLs de los frames solo se usan para detectar riesgo; no entran en
        el registro de la ejecución.
        """
        self._require_active_run()
        visited_at = self._clock()
        split_url = urlsplit(url)
        sanitized_url = urlunsplit(
            (split_url.scheme, split_url.netloc, split_url.path, "", "")
        )
        self._pages.append(PageVisit(url=sanitized_url, visited_at=visited_at))

        signal = detect_risk(
            url=url, title=title, content=content, frame_urls=frame_urls
        )
        if signal is None:
            return

        self._ended = True
        self._blocker.block(signal=signal.value, when=visited_at)
        self._write_run_log(
            finished_at=self._clock(),
            signal=signal,
            result="stopped_by_risk",
        )
        raise RiskDetectedError(signal)

    def finish(self, *, result: str) -> None:
        """Termina la ejecución sin señal y escribe su único registro."""
        self._require_active_run()
        finished_at = self._clock()
        self._ended = True
        self._write_run_log(finished_at=finished_at, signal=None, result=result)

    def _require_active_run(self) -> None:
        if not self._started or self._ended:
            raise RuntimeError("No hay una ejecución activa.")

    def _write_run_log(
        self,
        *,
        finished_at: datetime,
        signal: RiskSignal | None,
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
                signal=signal,
                result=result,
            )
        )


def build_run_brake(
    blocker: RunBlocker,
    log_writer: RunLogWriter,
    *,
    clock: Callable[[], datetime] = utc_now,
) -> RunBrake:
    return RunBrake(blocker, log_writer, clock=clock)
