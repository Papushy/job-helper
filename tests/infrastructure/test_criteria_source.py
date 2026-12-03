"""Pruebas de FileCriteriaSource con ficheros temporales ficticios (issue #20, TASK-15).

Todo ocurre en un directorio temporal. La plantilla `criteria.example.yaml`
es la base válida: no se lee `criteria.yaml` real.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from job_helper.domain.criteria import Criteria
from job_helper.domain.seniority import Seniority
from job_helper.infrastructure.storage.criteria import (
    CriteriaLoadError,
    FileCriteriaSource,
)

ROOT = Path(__file__).resolve().parents[2]
CRITERIA_EXAMPLE = ROOT / "criteria.example.yaml"


def _example_document() -> dict[str, Any]:
    loaded = yaml.safe_load(CRITERIA_EXAMPLE.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _write_document(path: Path, document: dict[str, Any]) -> Path:
    path.write_text(
        yaml.safe_dump(document, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return path


def test_valid_criteria_file_loads_criteria(tmp_path: Path) -> None:
    path = _write_document(tmp_path / "criteria.yaml", _example_document())

    criteria = FileCriteriaSource(path).load()

    assert isinstance(criteria, Criteria)
    assert criteria.preferences.desired_seniority is Seniority.MID


def test_missing_criteria_file_raises_naming_the_path(tmp_path: Path) -> None:
    path = tmp_path / "criteria.yaml"

    with pytest.raises(CriteriaLoadError) as exc_info:
        FileCriteriaSource(path).load()

    error = exc_info.value
    assert error.path == path
    assert str(path) in str(error)
    assert error.__cause__ is not None


@pytest.mark.parametrize("content", ["", "   \n"])
def test_empty_criteria_file_is_rejected_naming_the_path(
    tmp_path: Path, content: str
) -> None:
    path = tmp_path / "criteria.yaml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(CriteriaLoadError) as exc_info:
        FileCriteriaSource(path).load()

    assert exc_info.value.path == path
    assert str(path) in str(exc_info.value)


def test_invalid_field_names_the_field_and_the_path(tmp_path: Path) -> None:
    document = _example_document()
    document["preferences"]["desired_seniority"] = "principal"
    path = _write_document(tmp_path / "criteria.yaml", document)

    with pytest.raises(CriteriaLoadError) as exc_info:
        FileCriteriaSource(path).load()

    error = exc_info.value
    assert error.field == "preferences.desired_seniority"
    assert "preferences.desired_seniority" in str(error)
    assert str(path) in str(error)
    assert "principal" not in str(error)


def test_missing_required_field_names_the_field(tmp_path: Path) -> None:
    document = _example_document()
    del document["preferences"]["desired_seniority"]
    path = _write_document(tmp_path / "criteria.yaml", document)

    with pytest.raises(CriteriaLoadError) as exc_info:
        FileCriteriaSource(path).load()

    assert "preferences.desired_seniority" in str(exc_info.value)
