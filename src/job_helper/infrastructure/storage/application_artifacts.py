"""Escritura de artefactos Markdown bajo `data/applications/<linkedin_id>/`."""

from __future__ import annotations

import os
from pathlib import Path

from job_helper.domain.application_artifacts import (
    ADAPTED_CV_EN_NAME,
    ADAPTED_CV_ES_NAME,
    COVER_LETTER_EN_NAME,
    COVER_LETTER_ES_NAME,
    HONESTY_CHECKLIST_NAME,
    GeneratedApplicationBundle,
    HonestyChecklist,
    artifact_file_paths,
)
from job_helper.infrastructure.storage.no_follow import open_no_follow


class FileApplicationArtifactStore:
    """Escribe los Markdown de candidatura y sobrescribe si ya existen."""

    def __init__(self, data_dir: str | Path = "data") -> None:
        self._data_dir = Path(data_dir)

    def write(self, bundle: GeneratedApplicationBundle) -> tuple[str, ...]:
        offer_dir = self._data_dir / "applications" / bundle.linkedin_id
        offer_dir.mkdir(parents=True, exist_ok=True)
        _write_utf8(offer_dir / ADAPTED_CV_ES_NAME, bundle.adapted_cv_es)
        _write_utf8(offer_dir / ADAPTED_CV_EN_NAME, bundle.adapted_cv_en)
        _write_utf8(offer_dir / COVER_LETTER_ES_NAME, bundle.cover_letter_es)
        _write_utf8(offer_dir / COVER_LETTER_EN_NAME, bundle.cover_letter_en)
        _write_utf8(
            offer_dir / HONESTY_CHECKLIST_NAME,
            _render_honesty_checklist(bundle.honesty_checklist),
        )
        return artifact_file_paths(self._data_dir, bundle.linkedin_id)


def _render_honesty_checklist(checklist: HonestyChecklist) -> str:
    lines = ["# Checklist de honestidad", "", "## Destacados", ""]
    for item in checklist.highlights:
        lines.append(f"- **{item.job_point}** → `{item.canonical_section_id}`")
    lines.append("")
    return "\n".join(lines)


def _write_utf8(path: Path, content: str) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    descriptor = open_no_follow(path, flags)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(content)
        if not content.endswith("\n"):
            stream.write("\n")
