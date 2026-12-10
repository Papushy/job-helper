"""Pruebas de FileApplicationArtifactStore."""

from __future__ import annotations

from pathlib import Path

from job_helper.domain.application_artifacts import (
    ADAPTED_CV_EN_NAME,
    ADAPTED_CV_ES_NAME,
    COVER_LETTER_EN_NAME,
    COVER_LETTER_ES_NAME,
    HONESTY_CHECKLIST_NAME,
    GeneratedApplicationBundle,
    HonestyChecklist,
    HonestyHighlight,
    artifact_file_paths,
)
from job_helper.infrastructure.storage.application_artifacts import (
    FileApplicationArtifactStore,
)

_LINKEDIN_ID = "12345"


def _bundle() -> GeneratedApplicationBundle:
    return GeneratedApplicationBundle(
        linkedin_id=_LINKEDIN_ID,
        adapted_cv_es="CV adaptado ES ficticio.",
        adapted_cv_en="Adapted CV EN fictitious.",
        cover_letter_es="Carta ES ficticia.",
        cover_letter_en="Cover letter EN fictitious.",
        honesty_checklist=HonestyChecklist(
            highlights=(
                HonestyHighlight(
                    job_point="Python",
                    canonical_section_id="experiencia",
                ),
            )
        ),
    )


def test_write_creates_five_markdown_files(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    store = FileApplicationArtifactStore(data_dir)

    paths = store.write(_bundle())

    assert paths == artifact_file_paths(data_dir, _LINKEDIN_ID)
    offer_dir = data_dir / "applications" / _LINKEDIN_ID
    assert (
        (offer_dir / ADAPTED_CV_ES_NAME)
        .read_text(encoding="utf-8")
        .startswith("CV adaptado")
    )
    assert (offer_dir / ADAPTED_CV_EN_NAME).exists()
    assert (offer_dir / COVER_LETTER_ES_NAME).exists()
    assert (offer_dir / COVER_LETTER_EN_NAME).exists()
    checklist = (offer_dir / HONESTY_CHECKLIST_NAME).read_text(encoding="utf-8")
    assert "Python" in checklist
    assert "`experiencia`" in checklist


def test_write_overwrites_existing_artifacts(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    store = FileApplicationArtifactStore(data_dir)
    store.write(_bundle())

    updated = _bundle()
    updated = updated.model_copy(update={"adapted_cv_es": "CV actualizado."})
    store.write(updated)

    text = (data_dir / "applications" / _LINKEDIN_ID / ADAPTED_CV_ES_NAME).read_text(
        encoding="utf-8"
    )
    assert "CV actualizado." in text


def test_write_returns_paths_under_custom_data_dir(tmp_path: Path) -> None:
    data_dir = tmp_path / "custom-root"
    store = FileApplicationArtifactStore(data_dir)

    paths = store.write(_bundle())

    assert paths == artifact_file_paths(data_dir, _LINKEDIN_ID)
    assert all("custom-root/applications" in path for path in paths)
