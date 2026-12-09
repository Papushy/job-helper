"""Pruebas de FileCanonicalCvSource."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.infrastructure.storage.canonical_cv import FileCanonicalCvSource
from job_helper.shared.errors import DomainError

FAKE_CV = "# Experiencia\n\nPython ficticio.\n"


def test_load_returns_canonical_cv_with_section_ids(tmp_path: Path) -> None:
    path = tmp_path / "cv.md"
    path.write_text(FAKE_CV, encoding="utf-8")

    cv = FileCanonicalCvSource(path).load()

    assert cv.body == FAKE_CV
    assert cv.section_ids == ("experiencia",)


def test_missing_cv_raises_domain_not_found(tmp_path: Path) -> None:
    path = tmp_path / "cv.md"

    with pytest.raises(DomainError) as exc_info:
        FileCanonicalCvSource(path).load()

    assert exc_info.value.code == "canonical_cv.canonical_cv_missing"
    assert exc_info.value.__cause__ is not None


@pytest.mark.parametrize("content", ["", "   \n"])
def test_empty_cv_raises_validation(tmp_path: Path, content: str) -> None:
    path = tmp_path / "cv.md"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(DomainError) as exc_info:
        FileCanonicalCvSource(path).load()

    assert exc_info.value.code == "canonical_cv.canonical_cv_empty"
