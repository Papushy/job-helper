"""Lectura del CV canónico desde un fichero Markdown local."""

from __future__ import annotations

from pathlib import Path

from job_helper.domain.application_artifacts import CanonicalCv, build_canonical_cv
from job_helper.shared.errors import fail


class FileCanonicalCvSource:
    """Satisface el puerto `CanonicalCvSource` leyendo el texto en UTF-8."""

    def __init__(self, path: str | Path = "cv.md") -> None:
        self._path = Path(path)

    def load(self) -> CanonicalCv:
        try:
            body = self._path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as cause:
            fail("canonical_cv", "canonical_cv_missing", cause=cause)
        return build_canonical_cv(body)
