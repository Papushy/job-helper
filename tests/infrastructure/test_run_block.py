"""Pruebas del bloqueo persistente con ficheros reales."""

from __future__ import annotations

import errno
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from job_helper.application.run_blocker import RunBlocker
from job_helper.infrastructure.storage.run_block import FileRunBlocker

_BLOCKED_AT = datetime(
    2026,
    12,
    2,
    11,
    30,
    tzinfo=timezone(timedelta(hours=2)),
)


def test_blocked_solo_depende_de_la_existencia_del_fichero(tmp_path: Path) -> None:
    path = tmp_path / "data" / "run-block"
    blocker = FileRunBlocker(path)
    assert not blocker.blocked()

    path.parent.mkdir()
    path.write_text("contenido arbitrario, no JSON", encoding="utf-8")

    assert blocker.blocked()
    assert path.read_text(encoding="utf-8") == "contenido arbitrario, no JSON"


def test_block_escribe_la_senal_y_la_fecha_en_utc(tmp_path: Path) -> None:
    path = tmp_path / "data" / "run-block"
    blocker = FileRunBlocker(path)

    blocker.block(signal="captcha", when=_BLOCKED_AT)

    assert isinstance(blocker, RunBlocker)
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "signal": "captcha",
        "blocked_at": "2026-12-02T09:30:00+00:00",
    }


def test_file_run_blocker_no_borra_el_fichero(tmp_path: Path) -> None:
    path = tmp_path / "data" / "run-block"
    blocker = FileRunBlocker(path)
    blocker.block(signal="session_closed", when=_BLOCKED_AT)
    original = path.read_bytes()

    assert blocker.blocked()
    assert path.read_bytes() == original
    assert not hasattr(blocker, "unblock")


def test_block_propaga_file_exists_error(tmp_path: Path) -> None:
    parent = tmp_path / "data"
    parent.write_text("no es un directorio", encoding="utf-8")
    blocker = FileRunBlocker(parent / "run-block")

    with pytest.raises(FileExistsError):
        blocker.block(signal="captcha", when=_BLOCKED_AT)

    assert parent.read_text(encoding="utf-8") == "no es un directorio"


_NO_FOLLOW = 1 << 30


def _spy_open(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    """Simula ``O_NOFOLLOW`` y anota los flags y el modo de cada apertura."""
    calls: list[tuple[int, int]] = []
    real_open = os.open

    def spy(path, flags, mode=0o777):
        calls.append((flags, mode))
        return real_open(path, flags & ~_NO_FOLLOW, mode)

    monkeypatch.setattr(os, "O_NOFOLLOW", _NO_FOLLOW, raising=False)
    monkeypatch.setattr(os, "open", spy)
    return calls


def _fake_symlink(monkeypatch: pytest.MonkeyPatch, link: Path) -> None:
    """Sin ``O_NOFOLLOW``, ``link`` es un enlace y abrirlo hace fallar el test."""
    monkeypatch.delattr(os, "O_NOFOLLOW", raising=False)
    monkeypatch.setattr(os.path, "islink", lambda path: Path(path) == link)
    monkeypatch.setattr(os, "open", lambda *args: pytest.fail("no debe abrir"))


def test_block_sin_o_nofollow_escribe_una_sola_linea(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delattr(os, "O_NOFOLLOW", raising=False)
    path = tmp_path / "data" / "run-block"

    FileRunBlocker(path).block(signal="captcha", when=_BLOCKED_AT)

    raw = path.read_bytes()
    assert raw.endswith(os.linesep.encode())
    [line] = raw.splitlines()
    assert json.loads(line)["signal"] == "captcha"


def test_block_sin_o_nofollow_rechaza_un_enlace_simbolico(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "run-block"
    path.write_text("intacto", encoding="utf-8")
    _fake_symlink(monkeypatch, path)

    with pytest.raises(OSError) as exc_info:
        FileRunBlocker(path).block(signal="captcha", when=_BLOCKED_AT)

    assert exc_info.value.errno == errno.ELOOP
    assert path.read_text(encoding="utf-8") == "intacto"


def test_block_abre_con_o_nofollow_y_modo_0600(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = _spy_open(monkeypatch)

    FileRunBlocker(tmp_path / "run-block").block(signal="captcha", when=_BLOCKED_AT)

    [(flags, mode)] = calls
    assert flags & _NO_FOLLOW
    assert flags & os.O_TRUNC
    assert mode == 0o600
