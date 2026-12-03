"""Pruebas de FileProfileSource y ProfileLoadError (issue #20, TASK-15).

Todo ocurre en un directorio temporal con datos ficticios.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.infrastructure.storage.profile import (
    FileProfileSource,
    ProfileLoadError,
)

FAKE_PROFILE = (
    "# Perfil ficticio\n\n## Dominado\n\nPython, SQL\n\n## En aprendizaje\n\nRust\n"
)


def test_valid_profile_returns_its_text(tmp_path: Path) -> None:
    path = tmp_path / "profile.md"
    path.write_text(FAKE_PROFILE, encoding="utf-8")

    assert FileProfileSource(path).load() == FAKE_PROFILE


def test_missing_profile_raises_profile_load_error_naming_the_path(
    tmp_path: Path,
) -> None:
    path = tmp_path / "profile.md"

    with pytest.raises(ProfileLoadError) as exc_info:
        FileProfileSource(path).load()

    error = exc_info.value
    assert error.path == path
    assert str(path) in str(error)
    assert isinstance(error.__cause__, OSError)


@pytest.mark.parametrize("content", ["", "   \n\t\n"])
def test_empty_profile_is_rejected_naming_the_path(
    tmp_path: Path, content: str
) -> None:
    path = tmp_path / "profile.md"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ProfileLoadError) as exc_info:
        FileProfileSource(path).load()

    error = exc_info.value
    assert error.path == path
    assert str(path) in str(error)
    assert "vacío" in error.reason


def test_unreadable_utf8_profile_raises_with_cause(tmp_path: Path) -> None:
    path = tmp_path / "profile.md"
    path.write_bytes(b"\xff\xfe\x00no es utf-8 \x80")

    with pytest.raises(ProfileLoadError) as exc_info:
        FileProfileSource(path).load()

    assert str(path) in str(exc_info.value)
    assert exc_info.value.__cause__ is not None


def test_default_path_is_profile_md_in_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "profile.md").write_text(FAKE_PROFILE, encoding="utf-8")

    assert FileProfileSource().load() == FAKE_PROFILE
