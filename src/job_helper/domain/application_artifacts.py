"""Rutas y reglas de los artefactos de candidatura bajo `data/`.

Dominio sin entrada ni salida. Los ficheros viven en
`data/applications/<linkedin_id>/`. El checklist de honestidad solo puede
referenciar secciones reconocidas en el CV canónico (`#` y `##`).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from job_helper.domain.model import DomainModel
from job_helper.domain.text_match import normalize
from job_helper.shared.errors import fail
from job_helper.shared.project_paths import PROJECT_ROOT

_APPLICATIONS_DIR: Final = "data/applications"

ADAPTED_CV_ES_NAME: Final = "adapted-cv.es.md"
ADAPTED_CV_EN_NAME: Final = "adapted-cv.en.md"
COVER_LETTER_ES_NAME: Final = "cover-letter.es.md"
COVER_LETTER_EN_NAME: Final = "cover-letter.en.md"
HONESTY_CHECKLIST_NAME: Final = "honesty-checklist.md"

_HEADING_RE: Final = re.compile(r"^\s*(#{1,2})\s+(.*?)\s*#*\s*$")


class CanonicalCv(DomainModel):
    """CV canónico en Markdown y los identificadores de sus secciones."""

    body: str
    section_ids: tuple[str, ...]


class HonestyHighlight(DomainModel):
    """Destacado del puesto enlazado a una sección del CV canónico."""

    job_point: str
    canonical_section_id: str


class HonestyChecklist(DomainModel):
    highlights: tuple[HonestyHighlight, ...]


class GeneratedApplicationBundle(DomainModel):
    """Cuatro documentos y el checklist para una oferta."""

    linkedin_id: str
    adapted_cv_es: str
    adapted_cv_en: str
    cover_letter_es: str
    cover_letter_en: str
    honesty_checklist: HonestyChecklist


def application_dir_rel(linkedin_id: str) -> str:
    return f"{_APPLICATIONS_DIR}/{linkedin_id}"


def artifact_relative_paths(linkedin_id: str) -> tuple[str, ...]:
    base = application_dir_rel(linkedin_id)
    return (
        f"{base}/{ADAPTED_CV_ES_NAME}",
        f"{base}/{ADAPTED_CV_EN_NAME}",
        f"{base}/{COVER_LETTER_ES_NAME}",
        f"{base}/{COVER_LETTER_EN_NAME}",
        f"{base}/{HONESTY_CHECKLIST_NAME}",
    )


_ARTIFACT_FILENAMES: Final = (
    ADAPTED_CV_ES_NAME,
    ADAPTED_CV_EN_NAME,
    COVER_LETTER_ES_NAME,
    COVER_LETTER_EN_NAME,
    HONESTY_CHECKLIST_NAME,
)


def _path_for_display(path: Path, *, project_root: Path) -> str:
    resolved = path.expanduser().resolve()
    try:
        return resolved.relative_to(project_root.resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()


def artifact_file_paths(
    data_dir: str | Path,
    linkedin_id: str,
    *,
    project_root: Path = PROJECT_ROOT,
) -> tuple[str, ...]:
    """Rutas de los cinco Markdown tal como conviene mostrarlas tras escribir."""
    offer_dir = Path(data_dir).expanduser().resolve() / "applications" / linkedin_id
    return tuple(
        _path_for_display(offer_dir / name, project_root=project_root)
        for name in _ARTIFACT_FILENAMES
    )


def parse_canonical_cv_section_ids(body: str) -> tuple[str, ...]:
    """Devuelve el título normalizado de cada encabezado `#` o `##`."""
    sections: list[str] = []
    for line in body.splitlines():
        match = _HEADING_RE.match(line)
        if match is not None:
            sections.append(normalize(match.group(2)))
    return tuple(sections)


def build_canonical_cv(body: str) -> CanonicalCv:
    trimmed = body.strip()
    if not trimmed:
        fail("canonical_cv", "canonical_cv_empty")
    return CanonicalCv(
        body=body,
        section_ids=parse_canonical_cv_section_ids(body),
    )


def validate_honesty_checklist(
    checklist: HonestyChecklist,
    cv: CanonicalCv,
) -> None:
    allowed = frozenset(cv.section_ids)
    for item in checklist.highlights:
        section_id = normalize(item.canonical_section_id)
        if section_id not in allowed:
            fail("honesty_checklist", "checklist_unknown_section")
