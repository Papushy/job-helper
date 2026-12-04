"""Pruebas del registro JSONL con ficheros reales."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from job_helper.application.run_log_writer import (
    PageVisit,
    RunLogEntry,
    RunLogWriter,
    RunNotice,
)
from job_helper.domain.risk_signal import RiskOrigin, RiskSignal
from job_helper.infrastructure.storage.run_log import JsonRunLog

_STARTED_AT = datetime(
    2026,
    12,
    2,
    10,
    0,
    tzinfo=timezone(timedelta(hours=1)),
)
_VISITED_AT = datetime(2026, 12, 2, 9, 1, tzinfo=timezone.utc)
_FINISHED_AT = datetime(2026, 12, 2, 9, 2, tzinfo=timezone.utc)


def _entry(
    *,
    result: str = "stopped_by_risk",
    signal: RiskSignal | None = RiskSignal.CAPTCHA,
    signal_marker: str | None = "/checkpoint",
    signal_origin: RiskOrigin | None = RiskOrigin.URL,
    notices: tuple[RunNotice, ...] = (),
) -> RunLogEntry:
    return RunLogEntry(
        started_at=_STARTED_AT,
        finished_at=_FINISHED_AT,
        pages=(
            PageVisit(
                url="https://www.linkedin.com/jobs/view/123",
                visited_at=_VISITED_AT,
            ),
        ),
        max_searches=2,
        max_offers_opened=7,
        max_profiles_visited=4,
        signal=signal,
        result=result,
        signal_marker=signal_marker,
        signal_origin=signal_origin,
        notices=notices,
    )


def test_write_solo_escribe_las_claves_del_contrato(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    writer = JsonRunLog(path)

    writer.write(_entry())

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    expected = {
        "started_at": "2026-12-02T09:00:00+00:00",
        "finished_at": "2026-12-02T09:02:00+00:00",
        "pages": [
            {
                "url": "https://www.linkedin.com/jobs/view/123",
                "visited_at": "2026-12-02T09:01:00+00:00",
            }
        ],
        "max_searches": 2,
        "max_offers_opened": 7,
        "max_profiles_visited": 4,
        "signal": "captcha",
        "signal_marker": "/checkpoint",
        "signal_origin": "url",
        "notices": [],
        "result": "stopped_by_risk",
    }
    assert isinstance(writer, RunLogWriter)
    assert list(payload) == list(expected)
    assert payload == expected
    assert list(payload["pages"][0]) == ["url", "visited_at"]


def test_write_guarda_avisos_y_origen_sin_urls_de_frames_ni_pid(
    tmp_path: Path,
) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    writer = JsonRunLog(path)

    writer.write(
        _entry(
            result="completed",
            signal=None,
            signal_marker=None,
            signal_origin=None,
            notices=("zero_cards",),
        )
    )
    writer.write(_entry(signal_origin=RiskOrigin.IFRAME, signal_marker="captcha"))

    completed, stopped = (
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
    )
    assert completed["notices"] == ["zero_cards"]
    assert completed["signal_marker"] is None
    assert completed["signal_origin"] is None
    assert stopped["signal_origin"] == "iframe"
    assert stopped["signal_marker"] == "captcha"
    text = path.read_text(encoding="utf-8")
    for forbidden in ("pid", "cookie", "li_at", "li.protechts", "uc=scraping"):
        assert forbidden not in text


def test_write_anade_una_linea_por_ejecucion(tmp_path: Path) -> None:
    path = tmp_path / "data" / "runs.jsonl"
    writer = JsonRunLog(path)

    writer.write(_entry())
    writer.write(_entry(result="completed", signal=None))

    entries = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(entries) == 2
    assert entries[0]["result"] == "stopped_by_risk"
    assert entries[0]["signal"] == "captcha"
    assert entries[1]["result"] == "completed"
    assert entries[1]["signal"] is None


def test_write_propaga_file_exists_error(tmp_path: Path) -> None:
    parent = tmp_path / "data"
    parent.write_text("no es un directorio", encoding="utf-8")
    writer = JsonRunLog(parent / "runs.jsonl")

    with pytest.raises(FileExistsError):
        writer.write(_entry())

    assert parent.read_text(encoding="utf-8") == "no es un directorio"
