"""Pruebas de rutas, secciones del CV canónico y validación del checklist."""

from __future__ import annotations

import pytest

from job_helper.domain.application_artifacts import (
    HonestyChecklist,
    HonestyHighlight,
    build_canonical_cv,
    parse_canonical_cv_section_ids,
    validate_honesty_checklist,
)
from job_helper.shared.errors import DomainError


def test_parse_canonical_cv_section_ids() -> None:
    body = "# Perfil\nTexto\n## Experiencia\nMás\n### Ignorado\n"
    assert parse_canonical_cv_section_ids(body) == ("perfil", "experiencia")


def test_artifact_paths_under_data_applications() -> None:
    from job_helper.domain.application_artifacts import artifact_relative_paths

    paths = artifact_relative_paths("12345")
    assert paths[0] == "data/applications/12345/adapted-cv.es.md"
    assert paths[-1] == "data/applications/12345/honesty-checklist.md"


def test_build_canonical_cv_rejects_empty() -> None:
    with pytest.raises(DomainError) as exc_info:
        build_canonical_cv("   ")
    assert exc_info.value.code == "canonical_cv.canonical_cv_empty"


def test_validate_honesty_checklist_accepts_known_sections() -> None:
    cv = build_canonical_cv("# Experiencia\nPython\n")
    checklist = HonestyChecklist(
        highlights=(
            HonestyHighlight(
                job_point="Backend",
                canonical_section_id="experiencia",
            ),
        )
    )
    validate_honesty_checklist(checklist, cv)


def test_validate_honesty_checklist_normalizes_section_id() -> None:
    cv = build_canonical_cv("# Experiencia\nPython\n")
    checklist = HonestyChecklist(
        highlights=(
            HonestyHighlight(
                job_point="Backend",
                canonical_section_id="Experiencia",
            ),
        )
    )
    validate_honesty_checklist(checklist, cv)


def test_validate_honesty_checklist_rejects_unknown_section() -> None:
    cv = build_canonical_cv("# Experiencia\nPython\n")
    checklist = HonestyChecklist(
        highlights=(
            HonestyHighlight(
                job_point="Go",
                canonical_section_id="formacion",
            ),
        )
    )
    with pytest.raises(DomainError) as exc_info:
        validate_honesty_checklist(checklist, cv)
    assert exc_info.value.code == "honesty_checklist.checklist_unknown_section"
